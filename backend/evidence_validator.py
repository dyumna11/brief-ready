from __future__ import annotations

from typing import Optional

from schemas import EvidenceValidationResult, LLMExtractedRequirement, RequirementStatus


def validate_quote(
    original_request: str,
    supporting_quote: Optional[str],
) -> EvidenceValidationResult:
    """
    Verify that a supporting quote is a non-empty exact substring of the
    original client request.

    Note: Exact quote matching confirms that the text exists verbatim in the
    client message; it does not prove that the AI's semantic interpretation
    is correct. Human review remains necessary.
    """
    if not original_request or not original_request.strip():
        return EvidenceValidationResult(
            is_valid=False,
            matched_quote=None,
            reason="Original client request is empty; no evidence can be verified.",
        )

    if supporting_quote is None or not supporting_quote.strip():
        return EvidenceValidationResult(
            is_valid=False,
            matched_quote=None,
            reason="No supporting quote was provided.",
        )

    candidate = supporting_quote.strip()
    if candidate in original_request:
        return EvidenceValidationResult(
            is_valid=True,
            matched_quote=candidate,
            reason="Exact quote found in original client request (human semantic review still required).",
        )

    return EvidenceValidationResult(
        is_valid=False,
        matched_quote=None,
        reason="Supporting quote does not appear verbatim in the original client request.",
    )


def validate_quotes(
    original_request: str,
    quotes: list[str],
) -> tuple[list[str], list[str]]:
    """
    Validate a list of supporting quotes against the original client request.
    Returns (valid_quotes, invalid_quotes) preserving order without duplicates.
    """
    valid: list[str] = []
    invalid: list[str] = []
    seen: set[str] = set()

    for raw in quotes:
        if not raw or not raw.strip():
            continue
        candidate = raw.strip()
        if candidate in seen:
            continue
        seen.add(candidate)
        res = validate_quote(original_request, candidate)
        if res.is_valid and res.matched_quote:
            valid.append(res.matched_quote)
        else:
            invalid.append(candidate)

    return valid, invalid


def validate_requirement_evidence(
    original_request: str,
    requirement: LLMExtractedRequirement,
) -> EvidenceValidationResult:
    """Validate supporting evidence for a single extracted requirement."""
    if requirement.status == RequirementStatus.MISSING:
        if requirement.supporting_quote and requirement.supporting_quote.strip():
            return EvidenceValidationResult(
                is_valid=False,
                matched_quote=None,
                reason="Missing requirements must not carry a supporting quote.",
            )
        return EvidenceValidationResult(
            is_valid=True,
            matched_quote=None,
            reason="Marked Missing; no supporting quote expected.",
        )

    return validate_quote(original_request, requirement.supporting_quote)
