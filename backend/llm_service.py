from __future__ import annotations

import asyncio
import json
import logging
import os
import random
import re
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlparse

import httpx
from pydantic import ValidationError

logger = logging.getLogger("briefready.llm")

RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}
MAX_RETRIES = 3

from schemas import (
    ALL_PARAMETERS,
    LLMExtractedRequirement,
    LLMExtractionResult,
    LLMSuggestion,
    RequirementParameter,
    RequirementStatus,
)

DEMO_SAMPLE_REQUEST = (
    "hey! can u make a site for my bakery, like 5 or 6 pages, "
    "with a menu and whatsapp button. my cousin will send pics. "
    "want it before diwali if possible"
)


class LLMConfigurationError(Exception):
    """Raised when the LLM API key or configuration is missing."""


class LLMTimeoutError(Exception):
    """Raised when the LLM API request times out."""


class LLMResponseError(Exception):
    """Raised when the LLM API returns an invalid status, JSON, or schema."""


class LLMRateLimitError(Exception):
    """Raised when the LLM API returns HTTP 429 rate limit exceeded."""


_SYSTEM_PROMPT = """You are a senior software requirements analyst for BriefReady.
Your job is to extract structured website project requirements from an informal client request.

CRITICAL RULES:
1. Evaluate these 10 parameters:
   - "Deliverable / Project type"
   - "Pages"
   - "Features"
   - "Design and style"
   - "Content ownership"
   - "Hosting and deployment"
   - "Deadline"
   - "Budget"
   - "Approval responsibility"
   - "Definition of done / Completion criteria"
2. For each parameter, break it into relevant atomic `sub_requirements` (typically 1–4 concise, project-relevant items; do not invent unnecessary sub-requirements).
   - Each sub-requirement MUST have its own independent `status` ("Confirmed", "Unclear", or "Missing") and its own `supporting_quotes` / `supporting_quote`.
   - Examples:
     - Design and style -> e.g. "Visual style", "Colour palette", "Brand guidelines".
     - Hosting and deployment -> e.g. "Domain ownership", "Hosting provider" (if a client owns a domain but hasn't purchased hosting, "Domain ownership" is Confirmed and "Hosting provider" is Missing or Unclear).
     - Features -> one sub-requirement per requested feature (plus any clearly implied unresolved sub-decision if relevant).
3. "Confirmed" or "Unclear" MUST include `supporting_quotes` (1 or more exact verbatim substrings) and `supporting_quote` (the primary exact verbatim substring). Every material claim MUST have a matching verbatim quote copied from ONE contiguous sentence/line of the client's message. Never stitch phrases from different sentences, never use "...", and never paraphrase or invent quotes.
4. "Missing" MUST have `supporting_quote: null` and `supporting_quotes: []`.
5. Extraction precision rules:
   - Negations & Constraints:
     * Explicit exclusions ("do not want online payments", "never collect payment information", "don't want customer accounts") and hard constraints ("must not exceed ₹50,000", "don't want the project to exceed ₹50,000") MUST be marked "Confirmed" and MUST preserve the negation/limit in `description` (e.g., "Excluded: online payments at launch", "Maximum budget: ₹50,000 (must not exceed)").
     * Uncertain or undecided negations ("might not need a mobile application", "haven't selected a hosting provider") MUST be marked "Unclear".
   - Tentative or conditional language ("ideally", "approximately", "around", "if possible", "depending on scope", "open to suggestions", "can discuss", "not decided yet", "haven't purchased") MUST be classified as "Unclear", never "Confirmed".
   - Budget: preserve exact currency symbols, numbers, and ranges verbatim (e.g., "₹35,000", "₹40,000–₹50,000", "₹50,000").
   - Features vs Pages: distinguish functional capabilities (Features) from dedicated page structure (Pages). Requesting that visitors "browse products" or "contact us" confirms the capability under Features, NOT dedicated pages under Pages unless the client explicitly named pages/sections.
   - Capabilities vs Implementation: if a client says they want to update prices/availability themselves, mark owner-managed updates as Confirmed under Content ownership or Features, and put specific implementation choices (e.g., CMS, admin dashboard) in `unsupported_suggestions` noting that the capability was requested while the interface is undecided.
   - Do not infer unrequested implementations from general capabilities (e.g., "contact us" does not prove a "contact form"; "browse products" does not prove an "online payment" flow).
   - Multi-fact sentences: split a single sentence with multiple independent facts into separate atomic `sub_requirements` with their own statuses and attach ONLY the specific supporting clause (rather than the whole sentence) when a precise clause exists (e.g., "We already own a domain, but we haven't selected a hosting provider." -> "Domain ownership": Confirmed with quote "We already own a domain"; "Hosting provider": Unclear with quote "we haven't selected a hosting provider"). Do not let an unresolved clause downgrade a separate confirmed fact (e.g., explicit "green and white" colours remain Confirmed even if visual style is uncertain).
   - Concrete values & separate dates:
     * Every Confirmed sub-requirement MUST put the actual value in `description` (e.g., "₹40,000", "June 15, 2026", "About page", "Priya (studio manager)"), NOT a generic category label like "Budget amount".
     * Multiple values in a category (such as multiple dates or multiple named pages) are NOT a conflict. Create a separate sub-requirement for each date with its purpose (e.g., "Design review date: May 10", "Final launch date: June 15"). Exact dates and explicitly named pages are Confirmed.
   - Deadline: preserve ALL deadline phrases and timing cues verbatim.
   - Definition of done / Completion criteria: subjective quality or completion expectations belong here as "Unclear" unless measurable acceptance criteria are stated.
6. Do NOT convert your own ideas into client requirements. Any unrequested product/website functionality (e.g., order management, menu management, notifications, payment gateway) MUST go into `unsupported_suggestions`, NEVER into `requirements`.
   - Do NOT put hosting provider recommendations in `unsupported_suggestions`; keep `unsupported_suggestions` strictly for unrequested product functionality.
   - Write neutral, accurate `reason` text explaining which requirement is unspecified and why the suggested implementation is only one possible solution (never invent client behaviour like frequent updates).
7. Identify any contradictions in `contradictions` (e.g., asking for a "simple" site alongside complex e-commerce).

Return ONLY valid JSON matching this schema:
{
  "project_summary": "1-2 sentence factual summary of what the client asked for.",
  "requirements": [
    {
      "parameter": "<one of the 10 parameter names>",
      "extracted_requirement": "<concise summary or 'Not mentioned'>",
      "status": "Confirmed | Unclear | Missing",
      "supporting_quote": "<primary exact verbatim substring or null>",
      "supporting_quotes": ["<exact verbatim substring 1>", "<exact verbatim substring 2>"],
      "ambiguity_reason": "<why unclear or missing, or null>",
      "is_relevant": true,
      "sub_requirements": [
        {
          "title": "<concise atomic requirement name>",
          "description": "<concise factual description>",
          "status": "Confirmed | Unclear | Missing",
          "supporting_quote": "<exact verbatim substring or null>",
          "supporting_quotes": ["<exact verbatim substring>"],
          "ambiguity_reason": "<why unclear or missing, or null>"
        }
      ]
    }
  ],
  "unsupported_suggestions": [
    {
      "title": "<feature name>",
      "description": "<what it is>",
      "related_parameter": "<optional parameter name or null>",
      "related_sub_requirement": "<optional sub-requirement title or null>",
      "reason": "<neutral explanation of why it may be useful>"
    }
  ],
  "contradictions": ["<description of any conflicting cues>"]
}
"""


def _extract_json_payload(raw_text: str) -> dict:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        # Extract outermost JSON object and strip trailing commas before } or ]
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end > start:
            candidate = cleaned[start : end + 1]
            candidate = re.sub(r",\s*([}\]])", r"\1", candidate)
            return json.loads(candidate)
        raise


def _parse_retry_after(header_value: str | None) -> float | None:
    if not header_value:
        return None
    raw = header_value.strip()
    try:
        seconds = float(raw)
        return max(0.0, min(seconds, 30.0))
    except ValueError:
        pass
    try:
        dt = parsedate_to_datetime(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        delta = (dt - datetime.now(timezone.utc)).total_seconds()
        return max(0.0, min(delta, 30.0))
    except (TypeError, ValueError):
        return None


def _compute_backoff_delay(
    attempt: int,
    retry_after: float | None,
    base_delay: float = 1.0,
) -> float:
    exp_delay = base_delay * (2**attempt) + random.uniform(0.1, 0.6)
    if retry_after is not None:
        return max(retry_after, base_delay) + random.uniform(0.05, 0.3)
    return min(exp_delay, 20.0)


async def extract_requirements_with_llm(client_request: str) -> LLMExtractionResult:
    """Call an OpenAI-compatible chat completions endpoint with retries and Pydantic validation."""
    api_key = os.getenv("LLM_API_KEY", "").strip()
    if not api_key:
        raise LLMConfigurationError(
            "LLM_API_KEY is not configured. Set it in .env or use Demo Mode."
        )

    base_url = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    model = os.getenv("LLM_MODEL", "gpt-4o-mini").strip() or "gpt-4o-mini"
    timeout_s = float(os.getenv("LLM_TIMEOUT_SECONDS", "30"))

    url = f"{base_url}/chat/completions"
    endpoint_host = urlparse(url).netloc
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": model,
        "temperature": 0.1,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": client_request},
        ],
    }

    response: httpx.Response | None = None
    total_attempts = MAX_RETRIES + 1

    async with httpx.AsyncClient(timeout=timeout_s) as client:
        for attempt in range(total_attempts):
            started = time.monotonic()
            try:
                response = await client.post(url, headers=headers, json=payload)
                elapsed_ms = int((time.monotonic() - started) * 1000)
                logger.info(
                    "LLM HTTP response host=%s model=%s attempt=%d/%d status=%d elapsed_ms=%d",
                    endpoint_host,
                    model,
                    attempt + 1,
                    total_attempts,
                    response.status_code,
                    elapsed_ms,
                )

                if response.status_code in RETRYABLE_STATUS_CODES and attempt < MAX_RETRIES:
                    retry_after = _parse_retry_after(response.headers.get("Retry-After"))
                    delay = _compute_backoff_delay(attempt, retry_after)
                    logger.warning(
                        "Retryable LLM status=%d host=%s model=%s attempt=%d/%d retry_after=%s delay_s=%.2f",
                        response.status_code,
                        endpoint_host,
                        model,
                        attempt + 1,
                        total_attempts,
                        retry_after,
                        delay,
                    )
                    await asyncio.sleep(delay)
                    continue

                response.raise_for_status()
                body = response.json()
                content = body["choices"][0]["message"]["content"]
                parsed = _extract_json_payload(content)
                return LLMExtractionResult.model_validate(parsed)
            except httpx.TimeoutException as exc:
                elapsed_ms = int((time.monotonic() - started) * 1000)
                logger.warning(
                    "LLM request timeout host=%s model=%s attempt=%d/%d elapsed_ms=%d",
                    endpoint_host,
                    model,
                    attempt + 1,
                    total_attempts,
                    elapsed_ms,
                )
                raise LLMTimeoutError(
                    f"LLM request timed out after {timeout_s:.0f} seconds."
                ) from exc
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code == 429:
                    raise LLMRateLimitError(
                        "LLM API rate limit exceeded after retries. Please wait a moment and try again."
                    ) from exc
                raise LLMResponseError(
                    f"LLM API returned HTTP {exc.response.status_code} after {attempt + 1} attempt(s): {exc.response.text[:300]}"
                ) from exc
            except httpx.HTTPError as exc:
                elapsed_ms = int((time.monotonic() - started) * 1000)
                logger.warning(
                    "LLM transport error host=%s model=%s attempt=%d/%d elapsed_ms=%d err=%s",
                    endpoint_host,
                    model,
                    attempt + 1,
                    total_attempts,
                    elapsed_ms,
                    type(exc).__name__,
                )
                raise LLMResponseError(f"Failed to reach LLM API: {exc}") from exc
            except (KeyError, IndexError, TypeError, json.JSONDecodeError, ValidationError) as exc:
                logger.warning(
                    "LLM invalid JSON/schema host=%s model=%s attempt=%d/%d err=%s",
                    endpoint_host,
                    model,
                    attempt + 1,
                    total_attempts,
                    type(exc).__name__,
                )
                if attempt < MAX_RETRIES:
                    delay = _compute_backoff_delay(attempt, None, base_delay=0.5)
                    await asyncio.sleep(delay)
                    continue
                if isinstance(exc, ValidationError):
                    raise LLMResponseError(f"LLM output failed schema validation: {exc}") from exc
                raise LLMResponseError(f"LLM returned invalid JSON structure: {exc}") from exc

    raise LLMResponseError("No response received from LLM API.")


def _find_verbatim_match(text: str, pattern: str) -> str | None:
    match = re.search(pattern, text, re.IGNORECASE)
    return match.group(0) if match else None


def get_demo_extraction(client_request: str) -> LLMExtractionResult:
    """
    Deterministic offline demo extractor so BriefReady can be demonstrated
    without an external LLM API key while still preserving exact verbatim quotes.
    """
    from schemas import LLMExtractedSubRequirement

    text = client_request.strip()

    if text.lower() == DEMO_SAMPLE_REQUEST.lower():
        return LLMExtractionResult(
            project_summary="Bakery website with menu and WhatsApp button.",
            requirements=[
                LLMExtractedRequirement(
                    parameter=RequirementParameter.DELIVERABLE_TYPE,
                    extracted_requirement="Bakery website",
                    status=RequirementStatus.CONFIRMED,
                    sub_requirements=[
                        LLMExtractedSubRequirement(
                            title="Website type",
                            description="Bakery website",
                            status=RequirementStatus.CONFIRMED,
                            supporting_quote="site for my bakery",
                            supporting_quotes=["site for my bakery"],
                        )
                    ],
                ),
                LLMExtractedRequirement(
                    parameter=RequirementParameter.PAGES,
                    extracted_requirement="5 or 6 pages (exact pages unspecified)",
                    status=RequirementStatus.UNCLEAR,
                    sub_requirements=[
                        LLMExtractedSubRequirement(
                            title="Page count and list",
                            description="Around 5 or 6 pages, specific pages not named",
                            status=RequirementStatus.UNCLEAR,
                            supporting_quote="like 5 or 6 pages",
                            supporting_quotes=["like 5 or 6 pages"],
                            ambiguity_reason="Approximate page count ('like 5 or 6 pages') without naming each page.",
                        )
                    ],
                ),
                LLMExtractedRequirement(
                    parameter=RequirementParameter.FEATURES,
                    extracted_requirement="Menu and WhatsApp button",
                    status=RequirementStatus.CONFIRMED,
                    sub_requirements=[
                        LLMExtractedSubRequirement(
                            title="Menu",
                            description="Menu",
                            status=RequirementStatus.CONFIRMED,
                            supporting_quote="a menu",
                            supporting_quotes=["a menu"],
                        ),
                        LLMExtractedSubRequirement(
                            title="WhatsApp button",
                            description="WhatsApp button",
                            status=RequirementStatus.CONFIRMED,
                            supporting_quote="whatsapp button",
                            supporting_quotes=["whatsapp button"],
                        ),
                    ],
                ),
                LLMExtractedRequirement(
                    parameter=RequirementParameter.DESIGN_AND_STYLE,
                    extracted_requirement="Not mentioned",
                    status=RequirementStatus.MISSING,
                ),
                LLMExtractedRequirement(
                    parameter=RequirementParameter.CONTENT_OWNERSHIP,
                    extracted_requirement="Cousin will send pics",
                    status=RequirementStatus.CONFIRMED,
                    sub_requirements=[
                        LLMExtractedSubRequirement(
                            title="Photos",
                            description="Client's cousin will send pics",
                            status=RequirementStatus.CONFIRMED,
                            supporting_quote="my cousin will send pics",
                            supporting_quotes=["my cousin will send pics"],
                        )
                    ],
                ),
                LLMExtractedRequirement(
                    parameter=RequirementParameter.HOSTING_AND_DEPLOYMENT,
                    extracted_requirement="Not mentioned",
                    status=RequirementStatus.MISSING,
                ),
                LLMExtractedRequirement(
                    parameter=RequirementParameter.DEADLINE,
                    extracted_requirement="Before Diwali if possible",
                    status=RequirementStatus.UNCLEAR,
                    sub_requirements=[
                        LLMExtractedSubRequirement(
                            title="Target launch date",
                            description="Before Diwali if possible",
                            status=RequirementStatus.UNCLEAR,
                            supporting_quote="before diwali if possible",
                            supporting_quotes=["before diwali if possible"],
                            ambiguity_reason="Tentative festival target ('if possible') without a firm calendar date.",
                        )
                    ],
                ),
                LLMExtractedRequirement(
                    parameter=RequirementParameter.BUDGET,
                    extracted_requirement="Not mentioned",
                    status=RequirementStatus.MISSING,
                ),
                LLMExtractedRequirement(
                    parameter=RequirementParameter.APPROVAL_RESPONSIBILITY,
                    extracted_requirement="Not mentioned",
                    status=RequirementStatus.MISSING,
                ),
                LLMExtractedRequirement(
                    parameter=RequirementParameter.DEFINITION_OF_DONE,
                    extracted_requirement="Not mentioned",
                    status=RequirementStatus.MISSING,
                ),
            ],
            unsupported_suggestions=[
                LLMSuggestion(
                    title="Order tracking",
                    description="Customer-facing order status lookup.",
                    related_parameter=RequirementParameter.FEATURES,
                    reason="Order tracking was not requested by the client.",
                ),
                LLMSuggestion(
                    title="Online ordering and payment checkout",
                    description="Cart and online payment gateway for bakery orders.",
                    related_parameter=RequirementParameter.FEATURES,
                    reason="Online ordering and payments were not requested; the client only asked for a menu and WhatsApp button.",
                ),
            ],
            contradictions=[],
        )

    reqs: list[LLMExtractedRequirement] = []

    # 1. Deliverable / Project type
    deliverable_quote = _find_verbatim_match(
        text,
        r"(?:e-?commerce website[^.,;\n]*|clothing brand[^.,;\n]*|website[^.,;\n]*|web app[^.,;\n]*|landing page[^.,;\n]*)",
    )
    if deliverable_quote:
        reqs.append(
            LLMExtractedRequirement(
                parameter=RequirementParameter.DELIVERABLE_TYPE,
                extracted_requirement=f"Website deliverable ({deliverable_quote})",
                status=RequirementStatus.CONFIRMED,
                supporting_quote=deliverable_quote,
            )
        )
    else:
        reqs.append(
            LLMExtractedRequirement(
                parameter=RequirementParameter.DELIVERABLE_TYPE,
                extracted_requirement="Not mentioned",
                status=RequirementStatus.MISSING,
            )
        )

    # 2. Pages
    pages_quote = _find_verbatim_match(text, r"(?:product pages|home\s*page|about page|contact page|pages)")
    if pages_quote:
        reqs.append(
            LLMExtractedRequirement(
                parameter=RequirementParameter.PAGES,
                extracted_requirement=f"Includes {pages_quote}, full sitemap unspecified",
                status=RequirementStatus.UNCLEAR,
                supporting_quote=pages_quote,
                ambiguity_reason="Client mentioned specific pages, but total page count and supporting pages (Home, About, Contact, Policies) are not defined.",
            )
        )
    else:
        reqs.append(
            LLMExtractedRequirement(
                parameter=RequirementParameter.PAGES,
                extracted_requirement="Not mentioned",
                status=RequirementStatus.MISSING,
            )
        )

    # 3. Features
    features_quote = _find_verbatim_match(text, r"(?:shopping cart|checkout|user accounts|booking|search|contact form)")
    if features_quote:
        reqs.append(
            LLMExtractedRequirement(
                parameter=RequirementParameter.FEATURES,
                extracted_requirement=f"Requested feature: {features_quote}",
                status=RequirementStatus.UNCLEAR,
                supporting_quote=features_quote,
                ambiguity_reason="Mentioned without specifying payment processing, inventory rules, or enquiry-only behaviour.",
            )
        )
    else:
        reqs.append(
            LLMExtractedRequirement(
                parameter=RequirementParameter.FEATURES,
                extracted_requirement="Not mentioned",
                status=RequirementStatus.MISSING,
            )
        )

    # 4. Design and style
    design_quote = _find_verbatim_match(text, r"(?:modern|simple|minimal(?:ist)?|clean|sleek|professional)")
    if design_quote:
        reqs.append(
            LLMExtractedRequirement(
                parameter=RequirementParameter.DESIGN_AND_STYLE,
                extracted_requirement=f"'{design_quote}' aesthetic",
                status=RequirementStatus.UNCLEAR,
                supporting_quote=design_quote,
                ambiguity_reason="Subjective style adjective without brand guidelines, colour palette, or reference sites.",
            )
        )
    else:
        reqs.append(
            LLMExtractedRequirement(
                parameter=RequirementParameter.DESIGN_AND_STYLE,
                extracted_requirement="Not mentioned",
                status=RequirementStatus.MISSING,
            )
        )

    # 5. Content ownership
    content_quote = _find_verbatim_match(text, r"(?:I will provide[^.,;\n]*|we will provide[^.,;\n]*|provide the images[^.,;\n]*)")
    if content_quote:
        reqs.append(
            LLMExtractedRequirement(
                parameter=RequirementParameter.CONTENT_OWNERSHIP,
                extracted_requirement="Client will supply imagery",
                status=RequirementStatus.CONFIRMED,
                supporting_quote=content_quote,
            )
        )
    else:
        reqs.append(
            LLMExtractedRequirement(
                parameter=RequirementParameter.CONTENT_OWNERSHIP,
                extracted_requirement="Not mentioned",
                status=RequirementStatus.MISSING,
            )
        )

    # 6. Hosting and deployment
    hosting_quote = _find_verbatim_match(text, r"(?:shopify|wordpress|webflow|vercel|aws|hosting|domain)")
    if hosting_quote:
        reqs.append(
            LLMExtractedRequirement(
                parameter=RequirementParameter.HOSTING_AND_DEPLOYMENT,
                extracted_requirement=f"Platform/hosting cue: {hosting_quote}",
                status=RequirementStatus.UNCLEAR,
                supporting_quote=hosting_quote,
                ambiguity_reason="Platform mentioned without clarifying account ownership, domain, or deployment responsibility.",
            )
        )
    else:
        reqs.append(
            LLMExtractedRequirement(
                parameter=RequirementParameter.HOSTING_AND_DEPLOYMENT,
                extracted_requirement="Not mentioned",
                status=RequirementStatus.MISSING,
            )
        )

    # 7. Deadline
    deadline_quote = _find_verbatim_match(text, r"(?:ASAP|as soon as possible|\d+\s*(?:days?|weeks?|months?)|by\s+[A-Za-z]+\s+\d+)")
    if deadline_quote:
        is_concrete = bool(re.search(r"\d", deadline_quote))
        reqs.append(
            LLMExtractedRequirement(
                parameter=RequirementParameter.DEADLINE,
                extracted_requirement=f"Timeline cue: {deadline_quote}",
                status=RequirementStatus.CONFIRMED if is_concrete else RequirementStatus.UNCLEAR,
                supporting_quote=deadline_quote,
                ambiguity_reason=None if is_concrete else "Relative urgency ('ASAP') without a target launch date.",
            )
        )
    else:
        reqs.append(
            LLMExtractedRequirement(
                parameter=RequirementParameter.DEADLINE,
                extracted_requirement="Not mentioned",
                status=RequirementStatus.MISSING,
            )
        )

    # 8-10: Budget, Approval, Definition of done
    budget_quote = _find_verbatim_match(
        text,
        r"([$€£¥₹]\s*\d[\d,]*|\b(?:rs\.?|inr)\s*\d[\d,]*|budget[^.;\n]*)",
    )
    reqs.append(
        LLMExtractedRequirement(
            parameter=RequirementParameter.BUDGET,
            extracted_requirement=budget_quote or "Not mentioned",
            status=RequirementStatus.UNCLEAR if budget_quote else RequirementStatus.MISSING,
            supporting_quote=budget_quote,
        )
    )
    reqs.append(
        LLMExtractedRequirement(
            parameter=RequirementParameter.APPROVAL_RESPONSIBILITY,
            extracted_requirement="Not mentioned",
            status=RequirementStatus.MISSING,
        )
    )
    reqs.append(
        LLMExtractedRequirement(
            parameter=RequirementParameter.DEFINITION_OF_DONE,
            extracted_requirement="Not mentioned",
            status=RequirementStatus.MISSING,
        )
    )

    # Ensure all 10 parameters are covered
    present = {r.parameter for r in reqs}
    for param in ALL_PARAMETERS:
        if param not in present:
            reqs.append(
                LLMExtractedRequirement(
                    parameter=param,
                    extracted_requirement="Not mentioned",
                    status=RequirementStatus.MISSING,
                )
            )

    suggestions = [
        LLMSuggestion(
            title="Order tracking",
            description="Customer-facing order status lookup and shipment tracking notifications.",
            related_parameter=RequirementParameter.FEATURES,
            reason="Commonly expected in e-commerce stores, but NOT mentioned in the client's request.",
        ),
        LLMSuggestion(
            title="Customer accounts & wishlists",
            description="User registration, login, saved addresses, and order history.",
            related_parameter=RequirementParameter.FEATURES,
            reason="Frequently paired with shopping carts, but NOT requested by the client.",
        ),
        LLMSuggestion(
            title="Automated tax & shipping calculation",
            description="Live carrier shipping rates and regional tax rules at checkout.",
            related_parameter=RequirementParameter.FEATURES,
            reason="Required for full online checkout, but client has not confirmed payment/checkout scope.",
        ),
    ]

    return LLMExtractionResult(
        project_summary=(
            "Client is requesting a website build"
            + (f" ({deliverable_quote})" if deliverable_quote else "")
            + " with several key scope, timeline, and commercial details still unconfirmed."
        ),
        requirements=reqs,
        unsupported_suggestions=suggestions,
        contradictions=[],
    )
