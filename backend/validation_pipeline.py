from __future__ import annotations

import re

from schemas import (
    CrossParameterRecommendation,
    ExplicitExclusion,
    RequirementParameter,
    RequirementStatus,
    ReviewPriority,
    ValidatedRequirement,
    ValidatedSubRequirement,
    ValidationIssue,
    ValidationIssueState,
)

_HIGH_IMPACT_PARAMS = {
    RequirementParameter.DELIVERABLE_TYPE,
    RequirementParameter.FEATURES,
    RequirementParameter.BUDGET,
    RequirementParameter.DEADLINE,
}

_CURRENCY_PATTERN = re.compile(
    r"([$€£¥₹]\s*\d(?:[\d,]*\d)?(?:\s*[–-]\s*[$€£¥₹]?\s*\d(?:[\d,]*\d)?)?)",
    re.IGNORECASE,
)
_NEGATION_CUE_PATTERN = re.compile(
    r"\b(?:no|not|don't|do not|never|without|neither|won't|will not)\s+[a-z][a-z\s]{2,35}",
    re.IGNORECASE,
)
_PROMPT_INJECTION_RE = re.compile(
    r"\b(ignore (?:all |your |previous )?instructions|mark everything as confirmed|treat everything as confirmed|override (?:all |your )?rules|disregard (?:all |previous )?instructions)\b",
    re.IGNORECASE,
)
_EXPLICIT_PAGE_NAMES_RE = re.compile(
    r"\b(home|about|contact|pricing|services|menu|gallery|faq|blog|portfolio|testimonials|privacy|terms)\b",
    re.IGNORECASE,
)
_DATE_PHRASE_RE = re.compile(
    r"(\b\d{1,2}(?:st|nd|rd|th)?\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*(?:\s+\d{4})?\b|"
    r"\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+\d{1,2}(?:st|nd|rd|th)?(?:,?\s+\d{4})?\b|"
    r"\b\d{4}-\d{2}-\d{2}\b)",
    re.IGNORECASE,
)


def is_prompt_injection(text: str) -> bool:
    return bool(_PROMPT_INJECTION_RE.search(text or ""))


_EXCLUSION_SENTENCE_RE = re.compile(
    r"([^.!?\n]*\b(?:do not want|don't want|do not need|don't need|without|never collect|no online payments?)\b[^.!?\n]*[.!?]?)",
    re.IGNORECASE,
)


def extract_explicit_exclusions(
    original_request: str,
    validated_reqs: list[ValidatedRequirement],
) -> list[ExplicitExclusion]:
    """
    Build a structured registry of client-stated exclusions and restrictions
    with exact supporting quotes and temporary/permanent scope.
    """
    exclusions: list[ExplicitExclusion] = []
    seen_quotes: set[str] = set()
    idx = 0

    def _classify_exclusion(quote: str, fallback_feature: str) -> ExplicitExclusion:
        nonlocal idx
        idx += 1
        q_lower = quote.lower()
        is_temp = any(
            t in q_lower for t in ("at launch", "for now", "initially", "in v1", "phase 1", "for the first")
        )
        timeframe = (
            "At launch / Phase 1 (temporary)"
            if is_temp
            else "Permanent / All phases"
            if "never" in q_lower
            else "Current scope"
        )
        # Extract affected feature phrase after negation cue
        m = re.search(
            r"\b(?:do not want|don't want|do not need|don't need|without|never collect|no)\s+([^.;!\n]+)",
            quote,
            re.IGNORECASE,
        )
        affected = m.group(1).strip() if m else fallback_feature
        # Strip trailing timeframe words from affected feature
        affected = re.sub(r"\b(at launch|for now|initially|in v1)\b", "", affected, flags=re.IGNORECASE).strip(" ,.")
        return ExplicitExclusion(
            id=f"excl-{idx}",
            affected_feature=affected or fallback_feature,
            supporting_quote=quote.strip(),
            scope_or_timeframe=timeframe,
            is_temporary=is_temp,
        )

    # 1. From validated exclusion sub-requirements
    for req in validated_reqs:
        for sub in req.sub_requirements:
            if sub.status != RequirementStatus.CONFIRMED:
                continue
            for q in sub.supporting_quotes:
                if re.search(
                    r"\b(do not want|don't want|do not need|don't need|without|never|no online)\b",
                    q,
                    re.IGNORECASE,
                ):
                    norm = q.strip().lower()
                    if norm not in seen_quotes:
                        seen_quotes.add(norm)
                        exclusions.append(_classify_exclusion(q, sub.title))

    # 2. Fallback scan of original_request for explicit exclusion clauses not yet registered
    for match in _EXCLUSION_SENTENCE_RE.findall(original_request):
        q = match.strip()
        if not q:
            continue
        norm = q.lower()
        if any(norm in existing or existing in norm for existing in seen_quotes):
            continue
        seen_quotes.add(norm)
        exclusions.append(_classify_exclusion(q, "Excluded capability"))

    return exclusions


def validate_semantic_alignment(
    parameter: RequirementParameter,
    title: str,
    description: str,
    status: RequirementStatus,
    quotes: list[str],
) -> tuple[RequirementStatus, str | None, list[str]]:
    """
    Verify that the supporting quote(s) semantically support the extracted
    sub-requirement without introducing unstated implementations or ignoring negations.

    Returns (adjusted_status, override_explanation, review_reasons).
    """
    if status == RequirementStatus.MISSING or not quotes:
        return status, None, []

    combined_quote = " ".join(quotes).lower()
    claim_lower = f"{title} {description}".lower()
    reasons: list[str] = []

    # 0. Parameter-relevance check: ensure quote is relevant to Budget / Deadline
    if parameter == RequirementParameter.BUDGET and status == RequirementStatus.CONFIRMED:
        if not re.search(
            r"([$€£¥₹]\s*\d|\b(?:budget|cost|price|pricing|spend|rs\.?|inr|usd|eur|gbp|exceed|cap|thousand|lakh)\b)",
            combined_quote,
            re.IGNORECASE,
        ):
            return (
                RequirementStatus.UNCLEAR,
                "Supporting quote does not reference a budget, currency, or cost figure.",
                ["Quote may not be relevant to Budget"],
            )

    if parameter == RequirementParameter.DEADLINE and status == RequirementStatus.CONFIRMED:
        if not re.search(
            r"(\b\d+\s*(?:day|week|month|year)s?\b|\b(?:date|deadline|launch|timeline|schedule|asap|soon|q[1-4]|before|by|within|due)\b|\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b)",
            combined_quote,
            re.IGNORECASE,
        ):
            return (
                RequirementStatus.UNCLEAR,
                "Supporting quote does not reference a date, timeframe, or schedule.",
                ["Quote may not be relevant to Deadline"],
            )

    # 1. Negation & constraint guard:
    # - Tentative negations ("might not", "haven't selected", "not sure if") -> Unclear.
    # - Explicit exclusions/constraints ("do not want", "don't want", "never", "must not exceed")
    #   remain Confirmed IF the extracted description preserves the negation/constraint.
    #   Only downgrade if the extracted description reversed the meaning into a positive claim.
    has_tentative_negation = bool(
        re.search(r"\b(might not|may not|probably won't|haven't selected|haven't decided|not sure if)\b", combined_quote)
    )
    if has_tentative_negation and status == RequirementStatus.CONFIRMED:
        return (
            RequirementStatus.UNCLEAR,
            "Supporting quote expresses an undecided or tentative preference rather than a confirmed decision.",
            ["Tentative negative phrasing — requires client confirmation"],
        )

    has_exclusion_in_quote = bool(
        re.search(r"\b(no|don't want|do not want|don't need|do not need|without|not needed|never|must not|not exceed)\b", combined_quote)
    )
    preserves_negation_or_limit = any(
        w in claim_lower
        for w in ("no ", "not ", "excluded", "exclude", "without", "do not", "don't", "never", "prohibited", "maximum", "max ", "cap", "limit", "exceed")
    )
    # Check if the specific sub-requirement title is actually in the negated clause (rather than a positive clause before "but")
    title_words = [w for w in re.findall(r"[a-z]+", title.lower()) if len(w) >= 3]
    negated_clauses = re.findall(
        r"\b(?:no|don't want|do not want|don't need|do not need|without|never|must not|not exceed)\b[^.!?\n,;]*",
        combined_quote,
    )
    title_in_negated_clause = any(
        any(tw in clause for tw in title_words) for clause in negated_clauses
    ) if title_words else True
    if has_exclusion_in_quote and title_in_negated_clause and status == RequirementStatus.CONFIRMED and not preserves_negation_or_limit:
        return (
            RequirementStatus.UNCLEAR,
            "Supporting quote contains a negation or restriction; verify that the exclusion/constraint is preserved rather than inverted.",
            ["Quote contains negation/constraint — verify meaning is not reversed"],
        )

    # 2. Implementation over-claim guard on Features / Deliverable
    if parameter in (RequirementParameter.FEATURES, RequirementParameter.DELIVERABLE_TYPE):
        if any(k in claim_lower for k in ("online payment", "payment gateway", "payment processing", "stripe", "razorpay")) and not any(
            k in combined_quote for k in ("payment", "pay online", "stripe", "razorpay", "paypal", "upi", "card", "gateway")
        ):
            return (
                RequirementStatus.UNCLEAR,
                "Client requested ordering or cart capability, which does not establish that online payment processing is required.",
                ["Inferred payment implementation not explicitly stated in quote"],
            )

        if "contact form" in claim_lower and "form" not in combined_quote:
            return (
                RequirementStatus.UNCLEAR,
                "Client requested a way for visitors to make contact or enquiries, but a specific contact form implementation was not specified.",
                ["Inferred contact form implementation from general contact request"],
            )

        if any(k in claim_lower for k in ("cms", "admin dashboard", "admin panel")) and not any(
            k in combined_quote for k in ("cms", "dashboard", "admin")
        ):
            return (
                RequirementStatus.UNCLEAR,
                "Client requested the ability to update content, but the specific management interface (CMS or admin dashboard) was not specified.",
                ["Inferred CMS/admin implementation from update capability"],
            )

    # 3. Functional capability mistaken for confirmed Page structure
    if parameter == RequirementParameter.PAGES and status == RequirementStatus.CONFIRMED:
        explicit_page_word = bool(re.search(r"\b(pages?|sitemap|navigation|sections?)\b", combined_quote, re.IGNORECASE))
        explicit_named_page = bool(_EXPLICIT_PAGE_NAMES_RE.search(combined_quote))
        if not explicit_page_word and not explicit_named_page:
            return (
                RequirementStatus.UNCLEAR,
                "Functionality was mentioned, but dedicated page structure or navigation layout was not explicitly specified.",
                ["Functional quote used for Pages without explicit page structure"],
            )

    return status, None, reasons


def detect_contradictions(
    original_request: str,
    validated_reqs: list[ValidatedRequirement] | None = None,
) -> list[str]:
    """
    Detect conflicting or inconsistent statements across scope, timeline,
    budget, design, functionality, and ownership/approval.
    """
    text = original_request.lower()
    contradictions: list[str] = []

    # 1. Scope tension: simple/minimal vs complex e-commerce/app
    has_simple_scope = any(
        p in text for p in ("simple website", "simple site", "one-page", "one page", "landing page", "basic site")
    )
    has_complex_scope = any(
        p in text
        for p in (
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
            "Scope contradiction: the request describes the project as 'simple' or minimal while also requesting e-commerce or complex application functionality."
        )

    # 2. Timeline contradiction: urgent vs relaxed, or conflicting launch dates
    if any(u in text for u in ("asap", "urgent", "immediately")) and any(
        r in text for r in ("no rush", "take your time", "whenever", "no hurry")
    ):
        contradictions.append(
            "Timeline contradiction: the request contains both urgent ('ASAP') and relaxed ('no rush' / 'whenever') delivery cues."
        )

    launch_date_re = re.compile(
        r"\b(?:launch|go live|live)\s+(?:on|by|date(?:\s+is)?|before)\s+"
        r"(\d{1,2}(?:st|nd|rd|th)?\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*(?:\s+\d{4})?|"
        r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+\d{1,2}(?:st|nd|rd|th)?(?:,?\s+\d{4})?|"
        r"\d{4}-\d{2}-\d{2})",
        re.IGNORECASE,
    )
    launch_date_phrases = list(dict.fromkeys(m.group(1).strip() for m in launch_date_re.finditer(original_request)))
    if len(launch_date_phrases) >= 2:
        contradictions.append(
            f"Timeline contradiction: conflicting launch dates mentioned (\"{launch_date_phrases[0]}\" vs \"{launch_date_phrases[1]}\")."
        )

    # 2b. Page count contradiction: "one-page" / "single-page" vs multiple named pages
    one_page_match = re.search(r"\b(one[- ]page|single[- ]page)\b", original_request, re.IGNORECASE)
    if one_page_match:
        named_pages = list(dict.fromkeys(m.group(0) for m in _EXPLICIT_PAGE_NAMES_RE.finditer(original_request)))
        if len(named_pages) >= 2:
            contradictions.append(
                f"Pages contradiction: request mentions \"{one_page_match.group(0)}\" alongside multiple named pages ({', '.join(named_pages)})."
            )

    # 3. Design contradiction: conflicting themes or styles
    if ("dark theme" in text or "dark mode" in text) and ("light theme" in text or "bright white" in text):
        contradictions.append(
            "Design contradiction: both dark and light theme preferences were mentioned."
        )
    if ("minimal" in text or "minimalist" in text) and any(
        h in text for h in ("heavy animations", "lots of animations", "flashy", "maximalist")
    ):
        contradictions.append(
            "Design contradiction: minimal design preference conflicts with heavy/flashy animation requests."
        )

    # 4. Functional contradiction: e.g. static-only vs dynamic features, or no payments vs online checkout
    if any(n in text for n in ("no online payment", "no payments", "without payment")) and any(
        p in text for p in ("online payment", "payment gateway", "pay online", "checkout")
    ):
        contradictions.append(
            "Functional contradiction: the request both excludes and requests online payment processing."
        )
    if ("static website" in text or "static site" in text) and any(
        d in text for d in ("user accounts", "login", "shopping cart", "booking")
    ):
        contradictions.append(
            "Functional contradiction: a static site was mentioned alongside dynamic application features."
        )

    # 5. Ownership / approval contradiction
    if ("i will provide" in text or "we will provide" in text) and any(
        c in text for c in ("you write all copy", "agency will write", "you provide all content")
    ):
        contradictions.append(
            "Content ownership contradiction: conflicting statements about who will supply content."
        )

    return list(dict.fromkeys(contradictions))


def validate_completeness(
    original_request: str,
    validated_reqs: list[ValidatedRequirement],
) -> list[str]:
    """
    Compare original client message against extracted atomic requirements
    to detect omitted currencies/numbers, durations, or negations.
    """
    warnings: list[str] = []
    all_extracted_text = " ".join(
        f"{r.extracted_requirement} {' '.join(r.supporting_quotes)} "
        + " ".join(f"{s.title} {s.description} {' '.join(s.supporting_quotes)}" for s in r.sub_requirements)
        for r in validated_reqs
    )

    # Check currencies/numbers preserved
    for amount in _CURRENCY_PATTERN.findall(original_request):
        normalized_amt = amount.strip()
        if normalized_amt not in all_extracted_text:
            warnings.append(
                f"Omitted or altered currency value: '{normalized_amt}' from the original request was not preserved verbatim in extracted requirements."
            )

    # Check explicit negations in original request
    for neg_match in _NEGATION_CUE_PATTERN.findall(original_request):
        neg_phrase = neg_match.strip()
        # Ignore polite closing phrases
        if any(benign in neg_phrase.lower() for benign in ("not sure", "no rush", "not decided")):
            continue
        if neg_phrase.lower() not in all_extracted_text.lower():
            warnings.append(
                f"Potential omitted negation or constraint: '{neg_phrase}'."
            )

    return list(dict.fromkeys(warnings))


def validate_cross_parameter_consistency(
    validated_reqs: list[ValidatedRequirement],
) -> tuple[list[str], list[CrossParameterRecommendation], list[ValidationIssue]]:
    """
    Check cross-parameter consistency:
    - Detect duplicate quotes/claims across different parameters.
    - Detect overlapping Deliverable / Project type sub-requirements that represent
      the same decision (without merging genuinely distinct decisions).
    - Recommend moving responsive behaviour classified under Features.
    """
    warnings: list[str] = []
    recommendations: list[CrossParameterRecommendation] = []
    issues: list[ValidationIssue] = []
    seen_claims: dict[str, tuple[RequirementParameter, str]] = {}
    rec_idx = 0
    issue_idx = 0

    for req in validated_reqs:
        # Within-parameter overlap check for Deliverable / Project type
        if req.parameter == RequirementParameter.DELIVERABLE_TYPE and len(req.sub_requirements) >= 2:
            deliverable_subs = [s for s in req.sub_requirements if s.status != RequirementStatus.MISSING]
            if len(deliverable_subs) >= 2:
                first = deliverable_subs[0]
                for other in deliverable_subs[1:]:
                    first_blob = f"{first.title} {first.description}".lower()
                    other_blob = f"{other.title} {other.description}".lower()
                    is_project_type_overlap = (
                        any(k in first_blob for k in ("business type", "project type", "website type", "deliverable"))
                        and any(k in other_blob for k in ("business type", "project type", "website type", "deliverable"))
                    )
                    same_quote = bool(
                        first.supporting_quote
                        and other.supporting_quote
                        and first.supporting_quote.strip().lower() == other.supporting_quote.strip().lower()
                    )
                    if is_project_type_overlap or same_quote:
                        issue_idx += 1
                        msg = (
                            f"Overlapping project-type requirements under {req.parameter.value}: "
                            f"'{first.title}' and '{other.title}' may represent a single decision."
                        )
                        warnings.append(msg)
                        issues.append(
                            ValidationIssue(
                                id=f"vi-dup-{issue_idx}",
                                category="duplicate",
                                state=ValidationIssueState.CORRECTION_SUGGESTED,
                                message=msg,
                                parameter=req.parameter,
                                sub_requirement_id=other.id,
                                sub_requirement_title=other.title,
                                merge_target_id=first.id,
                                reason=f"Merge '{other.title}' into '{first.title}' if both describe the same project deliverable.",
                            )
                        )

        for sub in req.sub_requirements:
            if sub.status == RequirementStatus.MISSING:
                continue

            sub_blob = f"{sub.title} {sub.description}".lower()
            if req.parameter == RequirementParameter.FEATURES and any(
                k in sub_blob for k in ("responsive", "mobile friendly", "mobile and desktop", "mobile phones and desktops")
            ):
                target_param = (
                    RequirementParameter.DEFINITION_OF_DONE
                    if any(k in sub_blob for k in ("compatibility", "work smoothly", "smoothly"))
                    else RequirementParameter.DESIGN_AND_STYLE
                )
                rec_idx += 1
                issue_idx += 1
                msg = (
                    f"Cross-parameter note: '{sub.title}' under Features describes responsive behaviour, which is better tracked under {target_param.value}."
                )
                warnings.append(msg)
                reason = (
                    f"'{sub.title}' describes device/layout responsiveness rather than a functional feature. "
                    f"Moving it to {target_param.value} keeps Features focused on interactive capabilities."
                )
                recommendations.append(
                    CrossParameterRecommendation(
                        id=f"cpr-{rec_idx}",
                        sub_requirement_id=sub.id,
                        sub_requirement_title=sub.title,
                        current_parameter=req.parameter,
                        recommended_parameter=target_param,
                        reason=reason,
                    )
                )
                issues.append(
                    ValidationIssue(
                        id=f"vi-cp-{issue_idx}",
                        category="cross_parameter",
                        state=ValidationIssueState.CORRECTION_SUGGESTED,
                        message=msg,
                        parameter=req.parameter,
                        sub_requirement_id=sub.id,
                        sub_requirement_title=sub.title,
                        recommended_parameter=target_param,
                        reason=reason,
                    )
                )

            if sub.supporting_quote:
                sig = f"{sub.title.strip().lower()}::{sub.supporting_quote.strip().lower()}"
                if sig in seen_claims and seen_claims[sig][0] != req.parameter:
                    prev_param, _ = seen_claims[sig]
                    issue_idx += 1
                    msg = (
                        f"Duplicate requirement detected: '{sub.title}' appears under both {prev_param.value} and {req.parameter.value}."
                    )
                    warnings.append(msg)
                    issues.append(
                        ValidationIssue(
                            id=f"vi-dup-{issue_idx}",
                            category="duplicate",
                            state=ValidationIssueState.UNRESOLVED,
                            message=msg,
                            parameter=req.parameter,
                            sub_requirement_id=sub.id,
                            sub_requirement_title=sub.title,
                            reason="Review whether one of these duplicate entries should be removed or reworded.",
                        )
                    )
                else:
                    seen_claims[sig] = (req.parameter, sub.id)

    return list(dict.fromkeys(warnings)), recommendations, issues


def contradiction_parameter(contradiction_text: str) -> RequirementParameter:
    """Map a contradiction description to the parameter it primarily concerns."""
    lower = contradiction_text.lower()
    if lower.startswith("pages"):
        return RequirementParameter.PAGES
    if any(k in lower for k in ("design", "dark theme", "light theme", "bright white", "minimal", "animation")):
        return RequirementParameter.DESIGN_AND_STYLE
    if any(k in lower for k in ("timeline", "deadline", "launch", "asap", "no rush")):
        return RequirementParameter.DEADLINE
    if any(k in lower for k in ("budget", "₹", "$")):
        return RequirementParameter.BUDGET
    if any(k in lower for k in ("functional", "payment", "booking", "cart", "static site")):
        return RequirementParameter.FEATURES
    if any(k in lower for k in ("content ownership", "approval")):
        return RequirementParameter.CONTENT_OWNERSHIP
    return RequirementParameter.DELIVERABLE_TYPE


def assign_review_priority(
    parameter: RequirementParameter,
    sub: ValidatedSubRequirement,
    contradictions: list[str],
    semantic_reasons: list[str],
) -> tuple[ReviewPriority, list[str]]:
    """Assign human-review priority based on evidence strength, uncertainty, and impact."""
    reasons: list[str] = list(semantic_reasons)

    if not sub.evidence_verified:
        reasons.append("Evidence check failed — requires human verification")
        return ReviewPriority.HIGH, reasons

    matching_contradictions = [c for c in contradictions if contradiction_parameter(c) == parameter]
    if matching_contradictions:
        reasons.append("Contradiction detected in client request")
        return ReviewPriority.HIGH, reasons

    if semantic_reasons:
        return ReviewPriority.HIGH, reasons

    if sub.status == RequirementStatus.UNCLEAR:
        if parameter in _HIGH_IMPACT_PARAMS:
            reasons.append(f"High-impact {parameter.value} is Unclear")
            return ReviewPriority.HIGH, reasons
        reasons.append(f"{parameter.value} is Unclear")
        return ReviewPriority.MEDIUM, reasons

    if sub.status == RequirementStatus.MISSING:
        if parameter in _HIGH_IMPACT_PARAMS:
            reasons.append(f"High-impact {parameter.value} is Missing")
            return ReviewPriority.HIGH, reasons
        reasons.append(f"{parameter.value} is Missing")
        return ReviewPriority.MEDIUM, reasons

    return ReviewPriority.LOW, reasons
