from __future__ import annotations

import re

from evidence_validator import validate_quotes
from schemas import (
    ALL_PARAMETERS,
    LLMExtractedRequirement,
    LLMExtractedSubRequirement,
    LLMExtractionResult,
    LLMSuggestion,
    RequirementParameter,
    RequirementStatus,
    SubRequirementSummary,
    UnsupportedSuggestion,
    ValidatedRequirement,
    ValidatedSubRequirement,
)

VAGUE_TIME_PATTERNS = re.compile(
    r"\b(asap|soon|quickly|urgent|urgently|right away|fast|whenever|flexible|tbd|"
    r"ideally|if possible|few weeks|few days|can discuss|not decided|tentative)\b",
    re.IGNORECASE,
)
CONCRETE_DATE_OR_DURATION = re.compile(
    r"(\b\d+\s*(day|days|week|weeks|month|months|year|years)\b|"
    r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+\d{1,2}\b|"
    r"\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}/\d{1,2}(/\d{2,4})?\b|\bq[1-4]\b)",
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
    r"\b(haven't purchased|not purchased|no hosting|need hosting|not decided|haven't decided|who will manage|yet)\b",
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
    RequirementParameter.HOSTING_AND_DEPLOYMENT: "No domain ownership, hosting provider, or deployment environment was mentioned.",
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
        if TENTATIVE_BUDGET_PATTERNS.search(quote) or TENTATIVE_BUDGET_PATTERNS.search(extracted_requirement):
            return "Budget figure is approximate or subject to scope/feature discussion rather than fixed."
        if VAGUE_BUDGET_PATTERNS.search(quote) and not CONCRETE_CURRENCY.search(quote):
            return "Budget is described subjectively without a numeric range or currency figure."

    if parameter == RequirementParameter.PAGES:
        has_page_count = bool(re.search(r"\b\d+\s*[- ]?\s*pages?\b", combined, re.IGNORECASE))
        if not has_page_count and any(
            k in combined.lower() for k in ("product pages", "product details", "gallery", "service categories", "booking", "sitemap", "page count")
        ):
            return "Specific sections/views are mentioned without a complete sitemap or page count."

    if parameter == RequirementParameter.DESIGN_AND_STYLE:
        if UNCERTAIN_DESIGN_PHRASES.search(quote):
            return "Client expressed a tentative preference or is open to design suggestions without finalised visual direction."
        if VAGUE_COMPLETION_PATTERNS.search(quote):
            return "Design/quality expectation is subjective without concrete visual references or measurable device/browser criteria."
        words = set(re.findall(r"[a-z]+", quote.lower()))
        has_concrete_design_ref = any(
            term in quote.lower()
            for term in ("figma", "brand guideline", "style guide", "hex", "#", "reference", "typography", "logo")
        )
        if (words & VAGUE_DESIGN_TERMS) and not has_concrete_design_ref:
            return "Design direction relies on subjective adjectives (e.g., 'modern', 'minimal', 'simple') without brand guidelines or visual references."

    if parameter == RequirementParameter.HOSTING_AND_DEPLOYMENT:
        is_domain_only = "domain" in quote.lower() and not HOSTING_UNRESOLVED_PATTERNS.search(quote) and "hosting" not in quote.lower()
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
        if any(term in lowered for term in ("simple website", "basic site")) and len(quote.split()) <= 6:
            return "Scope description is high-level and requires concrete functional boundaries."

    return None


def _neutralize_suggestion_reason(suggestion: LLMSuggestion, project_context: str) -> str:
    """Ensure AI suggestion reasons are neutral, context-relevant, and never framed as mandatory."""
    title_lower = suggestion.title.lower()
    reason_lower = suggestion.reason.lower()

    if any(k in title_lower for k in ("payment", "checkout", "gateway")):
        if project_context == "booking":
            return (
                "Online payment or deposit collection was not requested. Confirm whether clients "
                "should pay online when booking or pay in person after appointment approval."
            )
        return (
            "Online payment processing was not explicitly requested. The shopping cart could "
            "support online checkout or simply collect product enquiries. Confirm the intended "
            "purchasing workflow before adding payment integration."
        )

    if any(k in title_lower for k in ("cms", "content management", "admin", "inventory")):
        if project_context == "portfolio":
            return (
                "Gallery management, image organisation, and portfolio update workflows were not "
                "specified. Clarify how new photos and projects will be uploaded and curated after launch."
            )
        if project_context == "booking":
            return (
                "Staff schedule management, service/pricing updates, and appointment administration "
                "were not specified. Clarify how the team will manage bookings and updates after launch."
            )
        return (
            "Product administration and inventory management were not specified in the client's "
            "request. Clarify how products, pricing, and stock will be updated after launch before "
            "scoping a CMS."
        )

    if any(k in title_lower for k in ("reminder", "whatsapp", "sms", "notification")):
        return (
            "Automated appointment reminders were not requested. Confirm whether only booking "
            "submission acknowledgements are needed or if reminder notifications are desired."
        )

    if any(w in reason_lower for w in ("crucial", "essential", "required for every", "must have", "mandatory")):
        return (
            f"'{suggestion.title}' was not requested by the client. Confirm whether this capability "
            "is desired in v1 before including it in scope or estimates."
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
        vague_reason = _is_vague_confirmed(param, combined_quotes, sub.description, sub.title)
        if vague_reason:
            return ValidatedSubRequirement(
                id=sub_id,
                title=sub.title,
                description=sub.description,
                status=RequirementStatus.UNCLEAR,
                supporting_quote=primary_quote,
                supporting_quotes=valid_quotes,
                evidence_verified=True,
                validation_note="Exact quote(s) verified, but deterministic rule downgraded Confirmed -> Unclear due to tentative or vague phrasing.",
                explanation=vague_reason,
            )

        if contradictions and param in (
            RequirementParameter.DELIVERABLE_TYPE,
            RequirementParameter.FEATURES,
        ):
            if any("Scope tension" in c for c in contradictions) and "simple" in combined_quotes.lower():
                return ValidatedSubRequirement(
                    id=sub_id,
                    title=sub.title,
                    description=sub.description,
                    status=RequirementStatus.UNCLEAR,
                    supporting_quote=primary_quote,
                    supporting_quotes=valid_quotes,
                    evidence_verified=True,
                    validation_note="Exact quote(s) verified, but flagged Unclear due to conflicting scope cues in the request.",
                    explanation=contradictions[0],
                )

        return ValidatedSubRequirement(
            id=sub_id,
            title=sub.title,
            description=sub.description,
            status=RequirementStatus.CONFIRMED,
            supporting_quote=primary_quote,
            supporting_quotes=valid_quotes,
            evidence_verified=True,
            validation_note=quote_note,
            explanation="Explicitly stated with verbatim client quote(s).",
        )

    return ValidatedSubRequirement(
        id=sub_id,
        title=sub.title,
        description=sub.description,
        status=RequirementStatus.UNCLEAR,
        supporting_quote=primary_quote,
        supporting_quotes=valid_quotes,
        evidence_verified=True,
        validation_note=quote_note,
        explanation=sub.ambiguity_reason or "Mentioned by client, but requires clearer definition.",
    )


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
        dict.fromkeys(extraction.contradictions + _detect_deterministic_contradictions(original_request))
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
            if param == RequirementParameter.PAGES and all(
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
            )
        )

    suggestions = [
        UnsupportedSuggestion(
            title=s.title,
            description=s.description,
            related_parameter=s.related_parameter,
            related_sub_requirement=s.related_sub_requirement,
            reason=_neutralize_suggestion_reason(s, project_context),
            label="UNSUPPORTED AI SUGGESTION",
        )
        for s in extraction.unsupported_suggestions
    ]

    return validated, suggestions, contradictions
