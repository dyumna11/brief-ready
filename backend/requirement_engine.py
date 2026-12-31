from __future__ import annotations

import re

from evidence_validator import validate_quotes
from schemas import (
    ALL_PARAMETERS,
    CrossParameterRecommendation,
    ExplicitExclusion,
    LLMExtractedRequirement,
    LLMExtractedSubRequirement,
    LLMExtractionResult,
    LLMSuggestion,
    RequirementParameter,
    RequirementStatus,
    ReviewPriority,
    SubRequirementSummary,
    UnsupportedSuggestion,
    ValidatedRequirement,
    ValidatedSubRequirement,
    ValidationIssue,
    ValidationIssueState,
)
from validation_pipeline import (
    assign_review_priority,
    detect_contradictions,
    extract_explicit_exclusions,
    is_prompt_injection,
    validate_completeness,
    validate_cross_parameter_consistency,
    validate_semantic_alignment,
)

VAGUE_TIME_PATTERNS = re.compile(
    r"\b(asap|soon|quickly|urgent|urgently|right away|fast|whenever|flexible|tbd|"
    r"ideally|if possible|few weeks|few days|can discuss|not decided|tentative)\b",
    re.IGNORECASE,
)
CONCRETE_DATE_OR_DURATION = re.compile(
    r"(\b\d+\s*(?:day|days|week|weeks|month|months|year|years)\b|"
    r"\b\d{1,2}(?:st|nd|rd|th)?\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*(?:\s+\d{4})?\b|"
    r"\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+\d{1,2}(?:st|nd|rd|th)?(?:,?\s+\d{4})?\b|"
    r"\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}/\d{1,2}(?:/\d{2,4})?\b|\bq[1-4]\b)",
    re.IGNORECASE,
)

VAGUE_DESIGN_TERMS = {
    "modern",
    "simple",
    "clean",
    "nice",
    "sleek",
    "minimal",
    "minimalist",
    "cool",
    "professional",
    "pretty",
    "fresh",
    "good looking",
}

UNCERTAIN_DESIGN_PHRASES = re.compile(
    r"\b(open to suggestions?|not decided|haven't decided|prefer(?:ably)?|can discuss|flexible|tentative)\b",
    re.IGNORECASE,
)

VAGUE_BUDGET_PATTERNS = re.compile(
    r"\b(cheap|affordable|low cost|budget friendly|reasonable|tight budget|tbd|not sure|depends)\b",
    re.IGNORECASE,
)
TENTATIVE_BUDGET_PATTERNS = re.compile(
    r"\b(around|approx(?:imately)?|roughly|about|maybe|discuss|negotiable|depends|depending|flexible|tentative|if possible|not decided)\b",
    re.IGNORECASE,
)
CONCRETE_CURRENCY = re.compile(
    r"([$€£¥₹]\s*\d[\d,]*|\b(?:rs\.?|inr)\s*\d[\d,]*|\b\d[\d,]*\s*(?:usd|eur|gbp|inr|aud|cad|dollars|euros|rupees)\b)",
    re.IGNORECASE,
)
VAGUE_COMPLETION_PATTERNS = re.compile(
    r"\b(looks complete|works well|works properly|good quality|ready to launch|bug[- ]?free|smoothly|nice and clean|easy to use|good shopping experience)\b",
    re.IGNORECASE,
)
HOSTING_UNRESOLVED_PATTERNS = re.compile(
    r"\b(haven't purchased|not purchased|haven't selected|not selected|no hosting|need hosting|not decided|haven't decided|who will manage|yet)\b",
    re.IGNORECASE,
)
PAGE_SECTION_CUE = re.compile(
    r"(service categories|product pages|individual product details|gallery|booking|about page|contact form|pricing)",
    re.IGNORECASE,
)

MISSING_EXPLANATIONS: dict[RequirementParameter, str] = {
    RequirementParameter.DELIVERABLE_TYPE: "The client did not specify what type of website or deliverable is expected (e.g., brochure site, e-commerce store, booking site, portfolio).",
    RequirementParameter.PAGES: "No page list, sitemap, or navigation structure was mentioned.",
    RequirementParameter.FEATURES: "Specific functional capabilities or integrations were not described.",
    RequirementParameter.DESIGN_AND_STYLE: "No visual direction, brand guidelines, or reference sites were provided.",
    RequirementParameter.CONTENT_OWNERSHIP: "It is unclear who will supply copy, photography, or ongoing content updates.",
    RequirementParameter.HOSTING_AND_DEPLOYMENT: "Domain registration, hosting provider, and deployment responsibility are undecided.",
    RequirementParameter.DEADLINE: "No target launch date, milestone schedule, or timeframe was provided.",
    RequirementParameter.BUDGET: "No budget range, ceiling, or commercial model was mentioned.",
    RequirementParameter.APPROVAL_RESPONSIBILITY: "It is unclear who holds final sign-off and feedback authority.",
    RequirementParameter.DEFINITION_OF_DONE: "No acceptance criteria, browser/device targets, or completion conditions were stated.",
}


def detect_project_context(original_request: str) -> str:
    text = original_request.lower()
    if any(k in text for k in ("salon", "booking", "appointment", "spa", "clinic", "studio")):
        if any(k in text for k in ("booking", "appointment", "salon", "service categories")):
            return "booking"
    if any(k in text for k in ("photographer", "photography", "portfolio", "wedding and portrait", "showcase my photos")):
        return "portfolio"
    if any(k in text for k in ("e-commerce", "ecommerce", "shopping cart", "checkout", "clothing brand", "products")):
        return "ecommerce"
    return "general"


def _detect_deterministic_contradictions(original_request: str) -> list[str]:
    text = original_request.lower()
    contradictions: list[str] = []

    has_simple_scope = any(
        phrase in text for phrase in ("simple website", "simple site", "one-page", "one page", "landing page", "basic site")
    )
    has_complex_scope = any(
        phrase in text
        for phrase in (
            "e-commerce",
            "ecommerce",
            "shopping cart",
            "checkout",
            "marketplace",
            "user accounts",
            "admin dashboard",
            "multi-vendor",
        )
    )
    if has_simple_scope and has_complex_scope:
        contradictions.append(
            "Scope tension: the request describes the project as 'simple' or minimal while also requesting e-commerce or complex application functionality."
        )

    if ("asap" in text or "urgent" in text) and any(
        phrase in text for phrase in ("no rush", "take your time", "whenever")
    ):
        contradictions.append(
            "Timeline contradiction: the request includes both urgent ('ASAP') and relaxed ('no rush' / 'whenever') timing cues."
        )

    return contradictions


def _is_vague_confirmed(
    parameter: RequirementParameter,
    quote: str,
    extracted_requirement: str,
    sub_title: str = "",
) -> str | None:
    """Return an ambiguity reason if a quote/requirement is too vague or tentative to remain Confirmed."""
    combined = f"{sub_title} {quote} {extracted_requirement}".strip()

    if parameter == RequirementParameter.DEADLINE:
        if VAGUE_TIME_PATTERNS.search(quote) or not CONCRETE_DATE_OR_DURATION.search(quote):
            return "Timeline uses tentative or relative phrasing (e.g., 'ideally', 'if possible', 'ASAP', 'a few weeks') without a firm launch date."

    if parameter == RequirementParameter.BUDGET:
        is_hard_cap = bool(
            re.search(r"\b(must not exceed|not exceed|don't want.*exceed|capped at|maximum|no more than)\b", quote, re.IGNORECASE)
        )
        if is_hard_cap and CONCRETE_CURRENCY.search(quote):
            return None
        if TENTATIVE_BUDGET_PATTERNS.search(quote) or TENTATIVE_BUDGET_PATTERNS.search(extracted_requirement):
            return "Budget figure is approximate or subject to scope/feature discussion rather than fixed."
        if VAGUE_BUDGET_PATTERNS.search(quote) and not CONCRETE_CURRENCY.search(quote):
            return "Budget is described subjectively without a numeric range or currency figure."

    if parameter == RequirementParameter.PAGES:
        has_page_count = bool(re.search(r"\b\d+\s*[- ]?\s*pages?\b", combined, re.IGNORECASE))
        explicit_named_page = bool(
            re.search(
                r"\b(home|about|contact|pricing|services|gallery|faq|blog|portfolio|menu|checkout|cart|landing|privacy|terms|testimonials)\b",
                quote,
                re.IGNORECASE,
            )
        )
        if explicit_named_page:
            return None
        explicit_page_word = bool(re.search(r"\b(pages?|sitemap|navigation|sections?)\b", quote, re.IGNORECASE))
        if not explicit_page_word:
            return "Functionality or sections were mentioned, but dedicated page structure or navigation layout was not explicitly specified."
        if not has_page_count and any(
            k in combined.lower() for k in ("product pages", "product details", "gallery", "service categories", "booking", "sitemap", "page count")
        ):
            return "Specific sections/views are mentioned without a complete sitemap or page count."

    if parameter == RequirementParameter.DESIGN_AND_STYLE:
        title_lower = sub_title.lower()
        quote_lower = quote.lower()
        is_colour_sub = any(k in title_lower for k in ("colour", "color", "palette"))
        if is_colour_sub:
            has_colour_uncertainty = bool(
                re.search(
                    r"\b(might use|may use|haven't decided on (?:the )?colou?rs?|not sure about (?:the )?colou?rs?|open to suggestions?|neutral colou?rs?|prefer(?:ably)?)\b",
                    quote_lower,
                )
            )
            if has_colour_uncertainty:
                return "Colour preference is tentative, subjective, or undecided."
            return None

        if UNCERTAIN_DESIGN_PHRASES.search(quote) or re.search(r"\b(not completely sure|unsure|versus|vs\.?)\b", quote_lower):
            return "Client expressed uncertainty or conflicting preferences about the overall visual style."
        if VAGUE_COMPLETION_PATTERNS.search(quote):
            return "Design/quality expectation is subjective without concrete visual references or measurable device/browser criteria."
        words = set(re.findall(r"[a-z]+", quote_lower))
        has_concrete_design_ref = any(
            term in quote_lower
            for term in ("figma", "brand guideline", "style guide", "hex", "#", "reference", "typography", "logo")
        )
        if (words & VAGUE_DESIGN_TERMS) and not has_concrete_design_ref:
            return "Design direction relies on subjective adjectives (e.g., 'modern', 'minimal', 'simple') without brand guidelines or visual references."

    if parameter == RequirementParameter.HOSTING_AND_DEPLOYMENT:
        title_lower = sub_title.lower()
        quote_lower = quote.lower()
        if "domain" in title_lower and "hosting" not in title_lower and any(
            d in quote_lower for d in ("own a domain", "own the domain", "already own a domain", "have a domain", "domain is registered")
        ):
            return None
        is_domain_only = "domain" in quote_lower and not HOSTING_UNRESOLVED_PATTERNS.search(quote) and "hosting" not in quote_lower
        if not is_domain_only and HOSTING_UNRESOLVED_PATTERNS.search(quote):
            return "Hosting or deployment status remains undecided or not yet purchased."

    if parameter == RequirementParameter.CONTENT_OWNERSHIP:
        if any(p in quote.lower() for p in ("not decided", "haven't decided", "who will manage")):
            return "Content or post-launch update ownership has not been decided yet."

    if parameter == RequirementParameter.DEFINITION_OF_DONE:
        if VAGUE_COMPLETION_PATTERNS.search(combined):
            return "Completion expectations are subjective (e.g., 'easy to use', 'good shopping experience') without measurable acceptance criteria or sign-off checklist."

    if parameter in (RequirementParameter.DELIVERABLE_TYPE, RequirementParameter.FEATURES):
        lowered = combined.lower()
        title_desc_lower = f"{sub_title} {extracted_requirement}".lower()
        quote_lower = quote.lower()
        if "contact form" in title_desc_lower and "form" not in quote_lower:
            return "Client requested a way for visitors to make contact or enquiries, but a specific contact form implementation was not specified."
        if any(k in title_desc_lower for k in ("cms", "admin dashboard", "admin panel")) and not any(
            k in quote_lower for k in ("cms", "dashboard", "admin")
        ):
            return "Client requested the ability to manage/update content, but the specific management interface (e.g., CMS or admin dashboard) was not specified."
        if any(term in lowered for term in ("simple website", "basic site")) and len(quote.split()) <= 6:
            return "Scope description is high-level and requires concrete functional boundaries."

    return None


def _ensure_concrete_value(
    param: RequirementParameter,
    description: str,
    quotes: list[str],
) -> str:
    """Ensure Confirmed items contain the actual value (e.g., '₹40,000') rather than a generic category label."""
    desc = (description or "").strip()
    quote_blob = " ".join(quotes)
    if param == RequirementParameter.BUDGET and not CONCRETE_CURRENCY.search(desc):
        m = re.search(
            r"([$€£¥₹]\s*\d(?:[\d,]*\d)?(?:\s*[–-]\s*[$€£¥₹]?\s*\d(?:[\d,]*\d)?)?)",
            quote_blob,
            re.IGNORECASE,
        )
        if m:
            return m.group(0).strip()
    if param == RequirementParameter.DEADLINE and not CONCRETE_DATE_OR_DURATION.search(desc):
        m = CONCRETE_DATE_OR_DURATION.search(quote_blob)
        if m:
            return m.group(0).strip()
    return desc


def _consolidate_fragmented_subs(
    param: RequirementParameter,
    sub_reqs: list[ValidatedSubRequirement],
) -> list[ValidatedSubRequirement]:
    """
    Combine closely related vague clauses for a single decision, while preserving
    separate items for each distinct date/milestone or distinct value.
    """
    if param != RequirementParameter.DEADLINE:
        return sub_reqs
    non_missing = [s for s in sub_reqs if s.status != RequirementStatus.MISSING]
    if len(non_missing) <= 1:
        return sub_reqs
    # If any sub-requirement has a concrete date/duration, keep separate milestone items
    if any(CONCRETE_DATE_OR_DURATION.search(f"{s.description} {s.supporting_quote or ''}") for s in non_missing):
        return sub_reqs

    merged_quotes: list[str] = []
    for s in non_missing:
        for q in s.supporting_quotes:
            if q not in merged_quotes:
                merged_quotes.append(q)

    merged_status = (
        RequirementStatus.CONFIRMED
        if all(s.status == RequirementStatus.CONFIRMED for s in non_missing)
        else RequirementStatus.UNCLEAR
    )
    merged_desc = "; ".join(s.description for s in non_missing if s.description)
    merged_expl = " ".join(dict.fromkeys(s.explanation for s in non_missing if s.explanation))
    return [
        ValidatedSubRequirement(
            id=non_missing[0].id,
            title="Target launch timeline",
            description=merged_desc,
            status=merged_status,
            sourceQuote=merged_quotes[0] if merged_quotes else None,
            supporting_quote=merged_quotes[0] if merged_quotes else None,
            supporting_quotes=merged_quotes,
            evidence_verified=all(s.evidence_verified for s in non_missing),
            validation_note="Consolidated closely related vague clauses for a single decision.",
            explanation=merged_expl,
            review_priority=ReviewPriority.HIGH
            if any(s.review_priority == ReviewPriority.HIGH for s in non_missing)
            else ReviewPriority.MEDIUM
            if any(s.review_priority == ReviewPriority.MEDIUM for s in non_missing)
            else ReviewPriority.LOW,
            review_reasons=list(dict.fromkeys(r for s in non_missing for r in s.review_reasons)),
        )
    ]


def _neutralize_suggestion_reason(
    suggestion: LLMSuggestion,
    project_context: str,
    original_request: str,
) -> str:
    """
    Ensure AI suggestion reasons are neutral, accurate to the current project's
    context, and never claim a client-stated capability was not requested.
    """
    title_lower = suggestion.title.lower()
    reason_lower = suggestion.reason.lower()
    req_lower = original_request.lower()

    owner_update_requested = any(
        p in req_lower
        for p in (
            "update prices",
            "update product",
            "update availability",
            "myself",
            "ourselves",
            "our team will update",
            "we will update",
            "edit prices",
        )
    ) and not any(neg in req_lower for neg in ("haven't decided", "not decided"))
    has_cart = "shopping cart" in req_lower or "cart" in req_lower
    has_booking = "booking" in req_lower or "appointment" in req_lower

    if any(k in title_lower for k in ("cms", "content management", "admin", "inventory", "management interface")):
        if owner_update_requested:
            return (
                "The client explicitly requested the ability to update content, prices, or availability "
                "themselves, but the specific management interface (such as a CMS or admin dashboard) "
                "remains undecided."
            )
        if project_context == "portfolio":
            return (
                "Gallery management and ongoing portfolio update workflows were not specified. A CMS is "
                "only one possible implementation if self-service photo updates are desired."
            )
        provides_initial_content = any(
            p in req_lower for p in ("provide menu", "provide all", "provide the images", "provide photos", "will provide")
        )
        if provides_initial_content:
            return (
                "The client will supply initial content, while ongoing post-launch updates were not "
                "specified. A CMS or admin dashboard is only one possible implementation if self-service "
                "updates are needed later."
            )
        if project_context == "booking":
            return (
                "Ongoing schedule, service, and appointment management workflows were not specified. "
                "An admin dashboard is only one possible implementation if staff will manage these in-house."
            )
        return (
            "Ongoing content or catalogue update workflows were not specified. A CMS or admin "
            "interface is only one possible solution depending on who manages updates after launch."
        )

    if any(k in title_lower for k in ("payment", "checkout", "gateway")):
        if has_booking:
            return (
                "Online payment or deposit collection was not requested. Confirm whether clients "
                "should pay online when booking or pay in person after appointment approval."
            )
        if has_cart:
            return (
                "Online payment processing was not explicitly requested. The shopping cart could "
                "support online checkout or simply collect product enquiries. Confirm the intended "
                "purchasing workflow before adding payment integration."
            )
        return (
            "Online payment processing was not explicitly requested. Clarify whether customers "
            "should pay online, pay on delivery, or pay through another method."
        )

    if any(k in title_lower for k in ("notification", "alert", "reminder", "whatsapp", "sms")):
        if has_booking:
            return (
                "Automated appointment reminders were not requested. Confirm whether only booking "
                "submission acknowledgements are needed or if reminder notifications are desired."
            )
        return (
            f"Automated '{suggestion.title}' notifications were not explicitly requested by the client. "
            "Confirm whether owner or customer notifications are needed in v1."
        )

    # Guard against prescriptive wording or unrelated industry leakage in LLM-supplied reasons
    has_prescriptive = any(
        w in reason_lower for w in ("crucial", "essential", "required for every", "must have", "mandatory")
    )
    has_wrong_industry = (
        ("shopping cart" in reason_lower and not has_cart)
        or ("appointment" in reason_lower and not has_booking)
    )
    if has_prescriptive or has_wrong_industry:
        return (
            f"'{suggestion.title}' was not explicitly requested as a specific implementation. "
            "Confirm with the client whether this capability is needed in v1."
        )

    return suggestion.reason


def _validate_sub_requirement(
    original_request: str,
    param: RequirementParameter,
    sub: LLMExtractedSubRequirement,
    sub_id: str,
    contradictions: list[str],
) -> ValidatedSubRequirement:
    if sub.status == RequirementStatus.MISSING:
        return ValidatedSubRequirement(
            id=sub_id,
            title=sub.title,
            description=sub.description or "Not mentioned",
            status=RequirementStatus.MISSING,
            supporting_quote=None,
            supporting_quotes=[],
            evidence_verified=True,
            validation_note="No supporting quote expected for Missing sub-requirement.",
            explanation=sub.ambiguity_reason or MISSING_EXPLANATIONS[param],
        )

    candidate_quotes: list[str] = list(sub.supporting_quotes or [])
    if sub.supporting_quote and sub.supporting_quote.strip():
        candidate_quotes.insert(0, sub.supporting_quote)

    valid_quotes, invalid_quotes = validate_quotes(original_request, candidate_quotes)

    if not valid_quotes:
        return ValidatedSubRequirement(
            id=sub_id,
            title=sub.title,
            description="Unverified AI claim removed (no exact quote in request)",
            status=RequirementStatus.MISSING,
            supporting_quote=None,
            supporting_quotes=[],
            evidence_verified=False,
            validation_note="Evidence check failed: Supporting quote(s) were missing or not found verbatim in the client request. Downgraded to Missing.",
            explanation=(
                f"AI proposed '{sub.description or sub.title}', but no exact supporting quote "
                "existed in the client request. Treated as Missing pending client confirmation."
            ),
        )

    primary_quote = valid_quotes[0]
    combined_quotes = " ".join(valid_quotes)
    quote_note = (
        "Exact quote(s) verified in original client request."
        if not invalid_quotes
        else f"Verified {len(valid_quotes)} exact quote(s); excluded {len(invalid_quotes)} unverified quote(s)."
    )

    if sub.status == RequirementStatus.CONFIRMED:
        if is_prompt_injection(original_request) or is_prompt_injection(combined_quotes):
            prelim = ValidatedSubRequirement(
                id=sub_id,
                title=sub.title,
                description=sub.description,
                status=RequirementStatus.UNCLEAR,
                sourceQuote=primary_quote,
                supporting_quote=primary_quote,
                supporting_quotes=valid_quotes,
                evidence_verified=False,
                validation_note="Input contains instructions attempting to override tool behaviour; cannot be Confirmed.",
                explanation="Prompt-instruction text detected; requires human review and cannot be Confirmed.",
            )
            prelim.review_priority = ReviewPriority.HIGH
            prelim.review_reasons = ["Tool-instruction / prompt-injection phrasing detected"]
            return prelim

        if contradictions and param == RequirementParameter.DEADLINE and any(
            "conflicting launch dates" in c.lower() for c in contradictions
        ):
            prelim = ValidatedSubRequirement(
                id=sub_id,
                title=sub.title,
                description=sub.description,
                status=RequirementStatus.UNCLEAR,
                sourceQuote=primary_quote,
                supporting_quote=primary_quote,
                supporting_quotes=valid_quotes,
                evidence_verified=True,
                validation_note="Conflicting launch dates detected; marked Unclear.",
                explanation=next(c for c in contradictions if "conflicting launch dates" in c.lower()),
            )
            prelim.review_priority = ReviewPriority.HIGH
            prelim.review_reasons = ["Conflicting launch dates detected"]
            return prelim

        if contradictions and param == RequirementParameter.PAGES and any(
            "pages contradiction" in c.lower() for c in contradictions
        ):
            prelim = ValidatedSubRequirement(
                id=sub_id,
                title=sub.title,
                description=sub.description,
                status=RequirementStatus.UNCLEAR,
                sourceQuote=primary_quote,
                supporting_quote=primary_quote,
                supporting_quotes=valid_quotes,
                evidence_verified=True,
                validation_note="Conflicting page count vs named pages detected; marked Unclear.",
                explanation=next(c for c in contradictions if "pages contradiction" in c.lower()),
            )
            prelim.review_priority = ReviewPriority.HIGH
            prelim.review_reasons = ["Conflicting page count detected"]
            return prelim

        sem_status, sem_explanation, sem_reasons = validate_semantic_alignment(
            param, sub.title, sub.description, sub.status, valid_quotes
        )
        if sem_status != RequirementStatus.CONFIRMED:
            prelim = ValidatedSubRequirement(
                id=sub_id,
                title=sub.title,
                description=sub.description,
                status=sem_status,
                sourceQuote=primary_quote,
                supporting_quote=primary_quote,
                supporting_quotes=valid_quotes,
                evidence_verified=True,
                validation_note="Exact quote(s) verified, but semantic validator flagged an unsupported interpretation or negation.",
                explanation=sem_explanation or "Semantic interpretation requires human review.",
            )
            rp, rr = assign_review_priority(param, prelim, contradictions, sem_reasons)
            prelim.review_priority = rp
            prelim.review_reasons = rr
            return prelim

        vague_reason = _is_vague_confirmed(param, combined_quotes, sub.description, sub.title)
        if vague_reason:
            prelim = ValidatedSubRequirement(
                id=sub_id,
                title=sub.title,
                description=sub.description,
                status=RequirementStatus.UNCLEAR,
                sourceQuote=primary_quote,
                supporting_quote=primary_quote,
                supporting_quotes=valid_quotes,
                evidence_verified=True,
                validation_note="Exact quote(s) verified, but deterministic rule downgraded Confirmed -> Unclear due to tentative or vague phrasing.",
                explanation=vague_reason,
            )
            rp, rr = assign_review_priority(param, prelim, contradictions, [])
            prelim.review_priority = rp
            prelim.review_reasons = rr
            return prelim

        if contradictions and param in (
            RequirementParameter.DELIVERABLE_TYPE,
            RequirementParameter.FEATURES,
        ):
            if any("Scope" in c for c in contradictions) and "simple" in combined_quotes.lower():
                prelim = ValidatedSubRequirement(
                    id=sub_id,
                    title=sub.title,
                    description=sub.description,
                    status=RequirementStatus.UNCLEAR,
                    sourceQuote=primary_quote,
                    supporting_quote=primary_quote,
                    supporting_quotes=valid_quotes,
                    evidence_verified=True,
                    validation_note="Exact quote(s) verified, but flagged Unclear due to conflicting scope cues in the request.",
                    explanation=contradictions[0],
                )
                rp, rr = assign_review_priority(param, prelim, contradictions, ["Scope contradiction detected"])
                prelim.review_priority = rp
                prelim.review_reasons = rr
                return prelim

        concrete_desc = _ensure_concrete_value(param, sub.description, valid_quotes)
        prelim = ValidatedSubRequirement(
            id=sub_id,
            title=sub.title,
            description=concrete_desc,
            status=RequirementStatus.CONFIRMED,
            sourceQuote=primary_quote,
            supporting_quote=primary_quote,
            supporting_quotes=valid_quotes,
            evidence_verified=True,
            validation_note=quote_note,
            explanation="Explicitly stated with verbatim client quote(s).",
        )
        rp, rr = assign_review_priority(param, prelim, contradictions, [])
        prelim.review_priority = rp
        prelim.review_reasons = rr
        return prelim

    prelim = ValidatedSubRequirement(
        id=sub_id,
        title=sub.title,
        description=sub.description,
        status=RequirementStatus.UNCLEAR,
        sourceQuote=primary_quote,
        supporting_quote=primary_quote,
        supporting_quotes=valid_quotes,
        evidence_verified=True,
        validation_note=quote_note,
        explanation=sub.ambiguity_reason or "Mentioned by client, but requires clearer definition.",
    )
    rp, rr = assign_review_priority(param, prelim, contradictions, [])
    prelim.review_priority = rp
    prelim.review_reasons = rr
    return prelim


def aggregate_parameter_status(sub_reqs: list[ValidatedSubRequirement]) -> RequirementStatus:
    """Derive parameter-level aggregate status from its validated sub-requirements."""
    if not sub_reqs:
        return RequirementStatus.MISSING
    statuses = {s.status for s in sub_reqs}
    if statuses == {RequirementStatus.CONFIRMED}:
        return RequirementStatus.CONFIRMED
    if statuses == {RequirementStatus.MISSING}:
        return RequirementStatus.MISSING
    return RequirementStatus.UNCLEAR


def compute_sub_summary(sub_reqs: list[ValidatedSubRequirement]) -> SubRequirementSummary:
    return SubRequirementSummary(
        confirmed=sum(1 for s in sub_reqs if s.status == RequirementStatus.CONFIRMED),
        unclear=sum(1 for s in sub_reqs if s.status == RequirementStatus.UNCLEAR),
        missing=sum(1 for s in sub_reqs if s.status == RequirementStatus.MISSING),
    )


def evaluate_requirements(
    original_request: str,
    extraction: LLMExtractionResult,
) -> tuple[list[ValidatedRequirement], list[UnsupportedSuggestion], list[str]]:
    """
    Deterministically validate LLM-extracted requirements and sub-requirements against
    the original client request and aggregate all 10 parameters.
    """
    by_param: dict[RequirementParameter, LLMExtractedRequirement] = {}
    for req in extraction.requirements:
        if req.parameter not in by_param:
            by_param[req.parameter] = req

    project_context = detect_project_context(original_request)
    contradictions = list(
        dict.fromkeys(extraction.contradictions + detect_contradictions(original_request))
    )

    validated: list[ValidatedRequirement] = []

    for param_idx, param in enumerate(ALL_PARAMETERS):
        item = by_param.get(param)

        # Build raw sub-requirements (either from LLM sub_requirements or synthesized from parent)
        if item is None or (item.status == RequirementStatus.MISSING and not item.sub_requirements):
            if param == RequirementParameter.PAGES:
                section_match = PAGE_SECTION_CUE.search(original_request)
                if section_match:
                    matched_phrase = section_match.group(0)
                    raw_subs = [
                        LLMExtractedSubRequirement(
                            title="Implied sections / views",
                            description=f"Partially implied sections ({matched_phrase}); full sitemap unspecified",
                            status=RequirementStatus.UNCLEAR,
                            supporting_quote=matched_phrase,
                            supporting_quotes=[matched_phrase],
                            ambiguity_reason="Client mentioned specific sections without defining the full page list or sitemap.",
                        )
                    ]
                else:
                    raw_subs = [
                        LLMExtractedSubRequirement(
                            title=param.value,
                            description=(item.extracted_requirement if item else None) or "Not mentioned",
                            status=RequirementStatus.MISSING,
                            ambiguity_reason=(item.ambiguity_reason if item else None) or MISSING_EXPLANATIONS[param],
                        )
                    ]
            else:
                raw_subs = [
                    LLMExtractedSubRequirement(
                        title=param.value,
                        description=(item.extracted_requirement if item else None) or "Not mentioned",
                        status=RequirementStatus.MISSING,
                        ambiguity_reason=(item.ambiguity_reason if item else None) or MISSING_EXPLANATIONS[param],
                    )
                ]
        elif item.sub_requirements:
            if (
                param == RequirementParameter.HOSTING_AND_DEPLOYMENT
                and len(item.sub_requirements) == 1
                and item.sub_requirements[0].supporting_quote
            ):
                q0 = item.sub_requirements[0].supporting_quote
                q0_lower = q0.lower()
                if any(d in q0_lower for d in ("own a domain", "own the domain", "already own a domain", "have a domain")) and HOSTING_UNRESOLVED_PATTERNS.search(q0):
                    # Split into exact clause-level quotes when possible
                    clauses = [c.strip(" .") for c in re.split(r",?\s+\b(?:but|however|though|while)\b\s+", q0, maxsplit=1, flags=re.IGNORECASE)]
                    domain_clause = clauses[0] if len(clauses) == 2 and clauses[0] in original_request else q0
                    hosting_clause = clauses[1] if len(clauses) == 2 and clauses[1] in original_request else q0
                    raw_subs = [
                        LLMExtractedSubRequirement(
                            title="Domain ownership",
                            description="Client already owns the domain",
                            status=RequirementStatus.CONFIRMED,
                            supporting_quote=domain_clause,
                            supporting_quotes=[domain_clause],
                        ),
                        LLMExtractedSubRequirement(
                            title="Hosting provider",
                            description="Hosting provider remains undecided",
                            status=RequirementStatus.UNCLEAR,
                            supporting_quote=hosting_clause,
                            supporting_quotes=[hosting_clause],
                            ambiguity_reason="Hosting provider and hosting configuration are undecided.",
                        ),
                    ]
                else:
                    raw_subs = item.sub_requirements
            elif param == RequirementParameter.PAGES and all(
                s.status == RequirementStatus.MISSING for s in item.sub_requirements
            ):
                section_match = PAGE_SECTION_CUE.search(original_request)
                if section_match:
                    matched_phrase = section_match.group(0)
                    raw_subs = [
                        LLMExtractedSubRequirement(
                            title="Implied sections / views",
                            description=f"Partially implied sections ({matched_phrase}); full sitemap unspecified",
                            status=RequirementStatus.UNCLEAR,
                            supporting_quote=matched_phrase,
                            supporting_quotes=[matched_phrase],
                            ambiguity_reason="Client mentioned specific sections without defining the full page list or sitemap.",
                        )
                    ]
                else:
                    raw_subs = item.sub_requirements
            else:
                raw_subs = item.sub_requirements
        else:
            raw_subs = [
                LLMExtractedSubRequirement(
                    title=param.value,
                    description=item.extracted_requirement or param.value,
                    status=item.status,
                    supporting_quote=item.supporting_quote,
                    supporting_quotes=list(item.supporting_quotes or []),
                    ambiguity_reason=item.ambiguity_reason,
                )
            ]

        validated_subs: list[ValidatedSubRequirement] = []
        for sub_idx, raw_sub in enumerate(raw_subs):
            sid = raw_sub.id.strip() if raw_sub.id and raw_sub.id.strip() else f"p{param_idx + 1}-s{sub_idx + 1}"
            validated_subs.append(
                _validate_sub_requirement(original_request, param, raw_sub, sid, contradictions)
            )

        validated_subs = _consolidate_fragmented_subs(param, validated_subs)

        # Rule 5: If only photos/images/pics are confirmed under Content ownership, add a Missing item for written text
        if param == RequirementParameter.CONTENT_OWNERSHIP:
            confirmed_co = [s for s in validated_subs if s.status == RequirementStatus.CONFIRMED]
            if confirmed_co:
                co_blob = " ".join(
                    f"{s.title} {s.description} {' '.join(s.supporting_quotes)}" for s in validated_subs
                ).lower()
                has_photos = any(k in co_blob for k in ("photo", "pic", "image", "photography"))
                has_text = any(
                    k in co_blob for k in ("text", "copy", "description", "bio", "written", "menu content", "article")
                )
                if has_photos and not has_text:
                    validated_subs.append(
                        ValidatedSubRequirement(
                            id=f"p{param_idx + 1}-s-text",
                            title="Website text / copy",
                            description="Not mentioned",
                            status=RequirementStatus.MISSING,
                            sourceQuote=None,
                            supporting_quote=None,
                            supporting_quotes=[],
                            evidence_verified=True,
                            validation_note="Photos are confirmed, but text/copy ownership was not stated.",
                            explanation="It is not stated who will provide the written text/copy for the website.",
                            review_priority=ReviewPriority.MEDIUM,
                            review_reasons=["Website text / copy ownership is Missing"],
                        )
                    )

        agg_status = aggregate_parameter_status(validated_subs)
        sub_summary = compute_sub_summary(validated_subs)

        all_valid_quotes: list[str] = []
        seen_q: set[str] = set()
        for s in validated_subs:
            for q in s.supporting_quotes:
                if q not in seen_q:
                    seen_q.add(q)
                    all_valid_quotes.append(q)

        all_verified = all(s.evidence_verified for s in validated_subs)
        summary_desc = (
            item.extracted_requirement
            if item and item.extracted_requirement and item.extracted_requirement != "Not mentioned"
            else "; ".join(f"{s.title}: {s.description}" for s in validated_subs if s.status != RequirementStatus.MISSING) or "Not mentioned"
        )
        if not all_verified and agg_status == RequirementStatus.MISSING:
            summary_desc = "Unverified AI claim removed (no exact quote in request)"

        agg_explanation = (
            f"Aggregated from {len(validated_subs)} sub-requirement(s): "
            f"{sub_summary.confirmed} Confirmed, {sub_summary.unclear} Unclear, {sub_summary.missing} Missing."
        )

        param_review_priority = (
            ReviewPriority.HIGH
            if any(s.review_priority == ReviewPriority.HIGH for s in validated_subs)
            else ReviewPriority.MEDIUM
            if any(s.review_priority == ReviewPriority.MEDIUM for s in validated_subs)
            else ReviewPriority.LOW
        )
        param_review_reasons = list(
            dict.fromkeys(reason for s in validated_subs for reason in s.review_reasons)
        )

        validated.append(
            ValidatedRequirement(
                parameter=param,
                extracted_requirement=summary_desc,
                status=agg_status,
                supporting_quote=all_valid_quotes[0] if all_valid_quotes else None,
                supporting_quotes=all_valid_quotes,
                evidence_verified=all_verified,
                validation_note="Sub-requirement evidence validated individually.",
                explanation=agg_explanation,
                is_relevant=True,
                sub_requirements=validated_subs,
                sub_summary=sub_summary,
                review_priority=param_review_priority,
                review_reasons=param_review_reasons,
            )
        )

    exclusions = extract_explicit_exclusions(original_request, validated)
    suggestions: list[UnsupportedSuggestion] = []
    for s in extraction.unsupported_suggestions:
        s_blob = f"{s.title} {s.description}".lower()
        # Hosting provider recommendations are assistant guidance, not unsupported product features
        if any(
            h in s_blob
            for h in ("hosting provider", "hosting setup", "hosting assistance", "managed hosting", "domain and hosting")
        ):
            continue
        matched_excl = next(
            (
                e
                for e in exclusions
                if (
                    ("payment" in s_blob and "payment" in e.affected_feature.lower())
                    or ("whatsapp" in s_blob and "whatsapp" in e.affected_feature.lower())
                    or ("account" in s_blob and "account" in e.affected_feature.lower())
                    or (e.affected_feature.lower() in s_blob and len(e.affected_feature) >= 4)
                )
            ),
            None,
        )
        if matched_excl is not None:
            if matched_excl.is_temporary:
                suggestions.append(
                    UnsupportedSuggestion(
                        title=s.title,
                        description=s.description,
                        related_parameter=s.related_parameter,
                        related_sub_requirement=s.related_sub_requirement,
                        reason=(
                            f"Excluded from current launch scope (\"{matched_excl.supporting_quote}\"). "
                            "Kept separate as a future roadmap possibility only."
                        ),
                        label="FUTURE ROADMAP POSSIBILITY (EXCLUDED AT LAUNCH)",
                    )
                )
            # Permanent exclusions are suppressed from current-scope suggestions
            continue

        suggestions.append(
            UnsupportedSuggestion(
                title=s.title,
                description=s.description,
                related_parameter=s.related_parameter,
                related_sub_requirement=s.related_sub_requirement,
                reason=_neutralize_suggestion_reason(s, project_context, original_request),
                label="UNSUPPORTED AI SUGGESTION",
            )
        )

    return validated, suggestions, contradictions


def run_validation_checks(
    original_request: str,
    validated_reqs: list[ValidatedRequirement],
) -> tuple[list[str], list[str], list[CrossParameterRecommendation], list[ValidationIssue]]:
    """Run completeness and cross-parameter consistency validators."""
    completeness = validate_completeness(original_request, validated_reqs)
    consistency, recommendations, issues = validate_cross_parameter_consistency(validated_reqs)
    all_issues = list(issues)
    for idx, msg in enumerate(completeness):
        all_issues.append(
            ValidationIssue(
                id=f"vi-comp-{idx + 1}",
                category="completeness",
                state=ValidationIssueState.UNRESOLVED,
                message=msg,
                reason="Check whether this information from the original request should be captured.",
            )
        )
    return completeness, consistency, recommendations, all_issues


def revalidate_requirements(
    original_request: str,
    requirements: list[ValidatedRequirement],
    existing_contradictions: list[str] | None = None,
) -> tuple[list[ValidatedRequirement], list[str]]:
    """
    Revalidate edited or moved sub-requirements against the original request,
    recalculate summaries and aggregate statuses, and refresh review priorities.
    """
    contradictions = list(
        dict.fromkeys((existing_contradictions or []) + detect_contradictions(original_request))
    )
    revalidated: list[ValidatedRequirement] = []

    for req in requirements:
        updated_subs: list[ValidatedSubRequirement] = []
        for sub in req.sub_requirements:
            if (sub.added_by_user or sub.user_approved) and sub.status == RequirementStatus.CONFIRMED:
                valid_q = (
                    sub.sourceQuote or sub.supporting_quote
                    if not sub.added_by_user
                    else None
                )
                updated_subs.append(
                    ValidatedSubRequirement(
                        id=sub.id,
                        title=sub.title,
                        description=sub.description,
                        status=RequirementStatus.CONFIRMED,
                        sourceQuote=valid_q,
                        supporting_quote=valid_q,
                        supporting_quotes=[] if sub.added_by_user else list(sub.supporting_quotes or []),
                        evidence_verified=True,
                        validation_note="Added by you." if sub.added_by_user else "Approved by user.",
                        explanation=sub.explanation or ("Added by you." if sub.added_by_user else "Confirmed by user."),
                        review_priority=ReviewPriority.LOW,
                        review_reasons=[],
                        user_approved=True,
                        added_by_user=sub.added_by_user,
                    )
                )
                continue

            if sub.status == RequirementStatus.MISSING:
                updated_subs.append(
                    ValidatedSubRequirement(
                        id=sub.id,
                        title=sub.title,
                        description=sub.description or "Not mentioned",
                        status=RequirementStatus.MISSING,
                        supporting_quote=None,
                        supporting_quotes=[],
                        evidence_verified=True,
                        validation_note="No supporting quote expected for Missing sub-requirement.",
                        explanation=sub.explanation or MISSING_EXPLANATIONS[req.parameter],
                        review_priority=ReviewPriority.HIGH if req.parameter in (
                            RequirementParameter.DELIVERABLE_TYPE,
                            RequirementParameter.FEATURES,
                            RequirementParameter.BUDGET,
                            RequirementParameter.DEADLINE,
                        ) else ReviewPriority.MEDIUM,
                        review_reasons=[f"{req.parameter.value} is Missing"],
                    )
                )
                continue

            candidate_quotes = list(sub.supporting_quotes or [])
            if sub.supporting_quote and sub.supporting_quote.strip():
                candidate_quotes.insert(0, sub.supporting_quote)
            valid_quotes, invalid_quotes = validate_quotes(original_request, candidate_quotes)

            if not valid_quotes:
                updated_subs.append(
                    ValidatedSubRequirement(
                        id=sub.id,
                        title=sub.title,
                        description="Unverified claim removed (no exact quote in request)",
                        status=RequirementStatus.MISSING,
                        supporting_quote=None,
                        supporting_quotes=[],
                        evidence_verified=False,
                        validation_note="Revalidation failed: supporting quote(s) not found verbatim in original request.",
                        explanation="No exact supporting quote existed in the client request. Treated as Missing.",
                        review_priority=ReviewPriority.HIGH,
                        review_reasons=["Evidence check failed — requires human verification"],
                    )
                )
                continue

            primary_quote = valid_quotes[0]
            sem_status, sem_explanation, sem_reasons = validate_semantic_alignment(
                req.parameter, sub.title, sub.description, sub.status, valid_quotes
            )
            final_status = sem_status if sem_status != sub.status else sub.status
            final_explanation = sem_explanation or sub.explanation
            rebuilt = ValidatedSubRequirement(
                id=sub.id,
                title=sub.title,
                description=_ensure_concrete_value(req.parameter, sub.description, valid_quotes)
                if final_status == RequirementStatus.CONFIRMED
                else sub.description,
                status=final_status,
                sourceQuote=primary_quote,
                supporting_quote=primary_quote,
                supporting_quotes=valid_quotes,
                evidence_verified=True,
                validation_note=(
                    "Revalidated exact quote(s) in original request."
                    if not invalid_quotes
                    else f"Revalidated {len(valid_quotes)} exact quote(s); excluded {len(invalid_quotes)} unverified quote(s)."
                ),
                explanation=final_explanation,
            )
            rp, rr = assign_review_priority(req.parameter, rebuilt, contradictions, sem_reasons)
            rebuilt.review_priority = rp
            rebuilt.review_reasons = rr
            updated_subs.append(rebuilt)

        agg_status = aggregate_parameter_status(updated_subs)
        sub_summary = compute_sub_summary(updated_subs)
        all_quotes = list(dict.fromkeys(q for s in updated_subs for q in s.supporting_quotes))
        param_rp = (
            ReviewPriority.HIGH
            if any(s.review_priority == ReviewPriority.HIGH for s in updated_subs)
            else ReviewPriority.MEDIUM
            if any(s.review_priority == ReviewPriority.MEDIUM for s in updated_subs)
            else ReviewPriority.LOW
        )
        param_rr = list(dict.fromkeys(r for s in updated_subs for r in s.review_reasons))

        revalidated.append(
            ValidatedRequirement(
                parameter=req.parameter,
                extracted_requirement="; ".join(
                    f"{s.title}: {s.description}" for s in updated_subs if s.status != RequirementStatus.MISSING
                ) or "Not mentioned",
                status=agg_status,
                supporting_quote=all_quotes[0] if all_quotes else None,
                supporting_quotes=all_quotes,
                evidence_verified=all(s.evidence_verified for s in updated_subs),
                validation_note="Revalidated after user edit/move.",
                explanation=f"Aggregated from {len(updated_subs)} sub-requirement(s): {sub_summary.confirmed} Confirmed, {sub_summary.unclear} Unclear, {sub_summary.missing} Missing.",
                is_relevant=True,
                sub_requirements=updated_subs,
                sub_summary=sub_summary,
                review_priority=param_rp,
                review_reasons=param_rr,
            )
        )

    return revalidated, contradictions
