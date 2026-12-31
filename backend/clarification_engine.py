from __future__ import annotations

import re

from schemas import (
    ClarificationQuestion,
    ExplicitExclusion,
    PriorityLevel,
    ProjectBrief,
    RequirementParameter,
    RequirementStatus,
    ValidatedRequirement,
    ValidatedSubRequirement,
)
from validation_pipeline import contradiction_parameter

HUMAN_REVIEW_NOTICE = (
    "Human review required: Exact quote matching confirms that the text appears verbatim in the "
    "client's message, not that the interpretation is semantically complete or legally binding. "
    "Confirm all Unclear and Missing items directly with the client before quoting or committing."
)

_PRIORITY_MAP: dict[RequirementParameter, tuple[PriorityLevel, list[str]]] = {
    RequirementParameter.DELIVERABLE_TYPE: (PriorityLevel.HIGH, ["Scope", "Cost", "Timeline"]),
    RequirementParameter.FEATURES: (PriorityLevel.HIGH, ["Scope", "Cost", "Timeline"]),
    RequirementParameter.BUDGET: (PriorityLevel.HIGH, ["Cost", "Scope"]),
    RequirementParameter.DEADLINE: (PriorityLevel.HIGH, ["Timeline", "Delivery expectations"]),
    RequirementParameter.PAGES: (PriorityLevel.HIGH, ["Scope", "Timeline"]),
    RequirementParameter.DESIGN_AND_STYLE: (PriorityLevel.MEDIUM, ["Scope", "Delivery expectations"]),
    RequirementParameter.CONTENT_OWNERSHIP: (PriorityLevel.MEDIUM, ["Timeline", "Delivery expectations"]),
    RequirementParameter.HOSTING_AND_DEPLOYMENT: (PriorityLevel.MEDIUM, ["Cost", "Delivery expectations"]),
    RequirementParameter.DEFINITION_OF_DONE: (PriorityLevel.MEDIUM, ["Delivery expectations", "Scope"]),
    RequirementParameter.APPROVAL_RESPONSIBILITY: (PriorityLevel.LOW, ["Timeline", "Delivery expectations"]),
}

_PRIORITY_ORDER = {
    PriorityLevel.HIGH: 0,
    PriorityLevel.MEDIUM: 1,
    PriorityLevel.LOW: 2,
}

_BUDGET_RANGE_RE = re.compile(
    r"([$€£¥₹]\s*\d(?:[\d,]*\d)?\s*[–-]\s*[$€£¥₹]?\s*\d(?:[\d,]*\d)?)",
    re.IGNORECASE,
)
_BUDGET_SINGLE_RE = re.compile(
    r"([$€£¥₹]\s*\d(?:[\d,]*\d)?|\b(?:rs\.?|inr)\s*\d(?:[\d,]*\d)?)",
    re.IGNORECASE,
)


def _all_quotes(item: ValidatedRequirement | ValidatedSubRequirement) -> list[str]:
    if item.supporting_quotes:
        return item.supporting_quotes
    if item.supporting_quote:
        return [item.supporting_quote]
    return []


def _infer_context(by_param: dict[RequirementParameter, ValidatedRequirement]) -> str:
    blob = " ".join(
        f"{r.extracted_requirement} {' '.join(_all_quotes(r))}"
        for r in by_param.values()
    ).lower()
    if any(k in blob for k in ("salon", "booking", "appointment", "service categories")):
        return "booking"
    if any(k in blob for k in ("photographer", "photography", "portfolio", "gallery")):
        return "portfolio"
    if any(k in blob for k in ("e-commerce", "ecommerce", "shopping cart", "product pages", "bakery", "cakes", "products")):
        return "ecommerce"
    return "general"


def _has_confirmed_update_ownership(by_param: dict[RequirementParameter, ValidatedRequirement]) -> bool:
    for param in (RequirementParameter.CONTENT_OWNERSHIP, RequirementParameter.FEATURES):
        req = by_param.get(param)
        if not req:
            continue
        for sub in req.sub_requirements:
            if sub.status != RequirementStatus.CONFIRMED:
                continue
            blob = f"{sub.title} {sub.description} {' '.join(_all_quotes(sub))}".lower()
            if any(
                k in blob
                for k in (
                    "update",
                    "manage",
                    "myself",
                    "ourselves",
                    "owner-managed",
                    "business manager",
                    "managers",
                    "staff will",
                )
            ):
                return True
    return False


def _question_for_sub_requirement(
    param: RequirementParameter,
    sub: ValidatedSubRequirement,
    by_param: dict[RequirementParameter, ValidatedRequirement],
    context: str,
    exclusions: list[ExplicitExclusion] | None = None,
) -> tuple[str, str, str] | None:
    """Return (semantic_topic_key, question_text, rationale) or None if already resolved."""
    title_lower = sub.title.lower()
    combined = f"{sub.title} {sub.description} {' '.join(_all_quotes(sub))}".lower()
    updates_confirmed = _has_confirmed_update_ownership(by_param)
    exclusions_list = exclusions or []

    if param == RequirementParameter.FEATURES:
        if any(k in combined for k in ("payment", "checkout", "shopping cart", "cart", "order")):
            if _is_excluded(("payment", "pay online"), exclusions_list):
                return (
                    "payment_method",
                    "Since online payments are excluded, should the cart/orders collect enquiries or support pay on collection/delivery?",
                    "Clarifying the offline order workflow avoids ambiguity without suggesting excluded online payments.",
                )
            return (
                "payment_method",
                "Should customers pay online, pay on delivery, or submit enquiries without online payment?",
                "Payment method selection determines checkout flow, gateway integration, and compliance scope.",
            )
        if any(k in combined for k in ("booking", "appointment")):
            return (
                "booking_approval",
                "Should booking requests be automatically confirmed or manually approved by staff?",
                "Automated scheduling vs manual staff approval affects backend workflow and calendar integration.",
            )
        if "gallery" in combined:
            return (
                "gallery_behavior",
                "Should the photo gallery include category filters, a lightbox view, or image captions?",
                "Clarifying gallery behaviour avoids rework during UI implementation.",
            )
        if sub.status == RequirementStatus.UNCLEAR:
            return (
                f"feature_{title_lower}",
                f"What exact behaviour is expected for '{sub.title}'?",
                "Clarifying unresolved feature behaviour prevents scope creep.",
            )
        return (
            "features_general",
            "Do you need any interactive features beyond static pages (e.g., contact forms, search, or integrations)?",
            "Unstated functional requirements can substantially alter development effort.",
        )

    if param == RequirementParameter.DELIVERABLE_TYPE:
        if "simple" in combined and any(k in combined for k in ("e-commerce", "ecommerce", "cart")):
            return (
                "deliverable_scope",
                "Are you expecting a lightweight storefront or a custom-built e-commerce store?",
                "Resolving this tension sets the technical architecture and baseline budget.",
            )
        return (
            "deliverable_type",
            "Are you expecting a marketing website, a full e-commerce store, or a custom web application?",
            "Defining the core deliverable type determines platform choice and architecture.",
        )

    if param == RequirementParameter.PAGES:
        if context == "booking":
            return (
                "pages_sitemap",
                "Which specific pages are needed (e.g., Home, Services & Pricing, Booking, About, Contact)?",
                "An agreed sitemap is required to estimate design and build time accurately.",
            )
        if context == "portfolio":
            return (
                "pages_sitemap",
                "Besides the gallery and about page, are any other pages needed (e.g., Packages/Services, Testimonials, Contact)?",
                "Confirming the full page list prevents late additions during design.",
            )
        if context == "ecommerce" or any(k in combined for k in ("product", "browse", "catalog", "cakes", "pastries", "baked")):
            full_blob = " ".join(
                f"{r.extracted_requirement} {' '.join(_all_quotes(r))}"
                for r in by_param.values()
            ).lower()
            has_named_categories = any(
                k in full_blob for k in ("cakes", "pastries", "baked goods", "clothing", "categories")
            )
            if has_named_categories:
                return (
                    "pages_sitemap",
                    "Approximately how many products are expected, and are there any additional categories or standalone pages needed beyond what you mentioned?",
                    "Product count and explicit page list determine catalog structure, design, and QA effort.",
                )
            return (
                "pages_sitemap",
                "How many products and categories are expected, and which additional pages (not already implied) are needed?",
                "Product count and explicit sitemap directly impact design, setup, and QA effort.",
            )
        return (
            "pages_sitemap",
            "Which specific pages or sections should be included at launch?",
            "An agreed sitemap is required to estimate design and build time accurately.",
        )

    if param == RequirementParameter.DESIGN_AND_STYLE:
        design_req = by_param.get(RequirementParameter.DESIGN_AND_STYLE)
        confirmed_colours = None
        if design_req:
            for s in design_req.sub_requirements:
                if s.status == RequirementStatus.CONFIRMED and any(
                    k in s.title.lower() for k in ("colour", "color", "palette")
                ):
                    confirmed_colours = s.supporting_quote or s.description
                    break
        if confirmed_colours:
            return (
                "design_visual_direction",
                f"With your stated colour preference ({confirmed_colours}), do you have 2–3 visual reference websites to resolve the overall style direction?",
                "Visual references resolve style ambiguity while preserving your confirmed colour palette.",
            )
        return (
            "design_visual_direction",
            "Do you have existing brand guidelines (logo, colours, fonts) or 2–3 visual reference websites you like?",
            "Brand assets and visual references align design direction without costly revisions.",
        )

    if param == RequirementParameter.CONTENT_OWNERSHIP:
        if updates_confirmed and any(k in title_lower for k in ("update", "manage", "price", "availability", "cms")):
            return None
        if "not decided" in combined or "who will manage" in combined:
            return (
                "content_ownership",
                "Who will provide initial copy/photos, and who will manage content updates after launch?",
                "Clarifying initial content delivery and post-launch ownership avoids launch delays.",
            )
        if "image" in combined or "photo" in combined:
            return (
                "content_ownership",
                "Will you also provide written copy and legal pages (Privacy/Terms), or should copywriting be included?",
                "Missing copy is one of the most common causes of website launch delays.",
            )
        return (
            "content_ownership",
            "Who will provide the website copy, images, and legal pages, and by when?",
            "Content readiness directly gates design finalization and launch dates.",
        )

    if param == RequirementParameter.HOSTING_AND_DEPLOYMENT:
        hosting_req = by_param.get(RequirementParameter.HOSTING_AND_DEPLOYMENT)
        domain_confirmed = False
        if hosting_req:
            domain_confirmed = any(
                s.status == RequirementStatus.CONFIRMED and "domain" in s.title.lower()
                for s in hosting_req.sub_requirements
            )
        if domain_confirmed:
            return (
                "hosting_and_deployment",
                "Which hosting provider do you prefer (if any), and who will handle deployment and ongoing hosting management?",
                "Hosting provider selection, deployment, and ongoing management affect both upfront and recurring costs.",
            )
        return (
            "hosting_and_deployment",
            "Who will arrange and manage domain registration, hosting, and deployment?",
            "Clarifying domain, hosting, and deployment ownership avoids launch bottlenecks and recurring cost surprises.",
        )

    if param == RequirementParameter.DEADLINE:
        return (
            "deadline_target",
            "Is there a specific launch date?",
            "Replacing relative urgency with a concrete target date prevents misaligned delivery expectations.",
        )

    if param == RequirementParameter.BUDGET:
        if sub.status == RequirementStatus.UNCLEAR:
            text_for_budget = f"{sub.description} {' '.join(_all_quotes(sub))}"
            range_match = _BUDGET_RANGE_RE.search(text_for_budget)
            if range_match:
                budget_range = range_match.group(0).strip()
                return (
                    "budget_clarification",
                    f"Is the {budget_range} range flexible depending on scope, or does it represent your current spending limit?",
                    "Clarifying whether the stated budget range is flexible or a hard cap aligns scope with cost.",
                )
            single_match = _BUDGET_SINGLE_RE.search(text_for_budget)
            budget_ref = single_match.group(0).strip() if single_match else "the stated budget"
            return (
                "budget_clarification",
                f"Is {budget_ref} a firm ceiling or flexible depending on the final feature set?",
                "Clarifying whether the stated figure is fixed or flexible aligns scope with cost.",
            )
        return (
            "budget_clarification",
            "What budget range have you allocated for this project?",
            "Budget alignment ensures proposed technical and design solutions are realistic.",
        )

    if param == RequirementParameter.APPROVAL_RESPONSIBILITY:
        return (
            "approval_owner",
            "Who provides final approval?",
            "Clear approval ownership prevents conflicting feedback and review bottlenecks.",
        )

    # DEFINITION_OF_DONE
    return (
        "definition_of_done",
        "What measurable criteria (target devices/browsers, speed, or sign-off checks) define launch readiness?",
        "Explicit completion criteria prevent ambiguity at handover and final invoicing.",
    )


def _is_excluded(topic_keywords: tuple[str, ...], exclusions: list[ExplicitExclusion]) -> bool:
    for excl in exclusions:
        blob = f"{excl.affected_feature} {excl.supporting_quote}".lower()
        if any(k in blob for k in topic_keywords):
            return True
    return False


def generate_clarification_questions(
    requirements: list[ValidatedRequirement],
    contradictions: list[str] | None = None,
    exclusions: list[ExplicitExclusion] | None = None,
) -> list[ClarificationQuestion]:
    """
    Generate prioritised, semantically deduplicated clarification questions from
    unresolved sub-requirements while suppressing already-Confirmed information.
    """
    exclusions_list = exclusions or []
    by_param: dict[RequirementParameter, ValidatedRequirement] = {
        r.parameter: r for r in requirements
    }
    context = _infer_context(by_param)
    questions: list[ClarificationQuestion] = []
    seen_topics: set[str] = set()
    seen_texts: set[str] = set()

    def _add_question(
        qid: str,
        topic_key: str,
        parameter: RequirementParameter,
        text: str,
        priority: PriorityLevel,
        impact_areas: list[str],
        rationale: str,
    ) -> None:
        normalized = text.strip().lower()
        if topic_key in seen_topics or normalized in seen_texts:
            return
        seen_topics.add(topic_key)
        seen_texts.add(normalized)
        questions.append(
            ClarificationQuestion(
                id=qid,
                parameter=parameter,
                question=text,
                priority=priority,
                impact_areas=impact_areas,
                rationale=rationale,
            )
        )

    q_counter = 0
    for req in requirements:
        subs = req.sub_requirements or [
            ValidatedSubRequirement(
                id="fallback",
                title=req.parameter.value,
                description=req.extracted_requirement,
                status=req.status,
                supporting_quote=req.supporting_quote,
                supporting_quotes=list(req.supporting_quotes or []),
                evidence_verified=req.evidence_verified,
                validation_note=req.validation_note,
                explanation=req.explanation,
            )
        ]

        for sub in subs:
            if sub.status == RequirementStatus.CONFIRMED:
                continue

            q_result = _question_for_sub_requirement(req.parameter, sub, by_param, context, exclusions_list)
            if q_result is None:
                continue

            topic_key, q_text, rationale = q_result
            q_counter += 1
            priority, impact_areas = _PRIORITY_MAP.get(
                req.parameter, (PriorityLevel.MEDIUM, ["Scope"])
            )
            if contradictions and req.parameter in (
                RequirementParameter.DELIVERABLE_TYPE,
                RequirementParameter.FEATURES,
            ):
                priority = PriorityLevel.HIGH

            _add_question(
                f"q-{q_counter}",
                topic_key,
                req.parameter,
                q_text,
                priority,
                impact_areas,
                rationale,
            )

    # Check unresolved implementation sub-decisions on Confirmed Features
    features_req = by_param.get(RequirementParameter.FEATURES)
    if features_req:
        feat_combined = " ".join(
            [features_req.extracted_requirement]
            + _all_quotes(features_req)
            + [f"{s.title} {s.description} {' '.join(_all_quotes(s))}" for s in features_req.sub_requirements]
        ).lower()
        if any(k in feat_combined for k in ("shopping cart", "cart", "place orders", "ordering")) and not any(
            k in feat_combined
            for k in (
                "payment",
                "stripe",
                "razorpay",
                "paypal",
                "upi",
                "checkout",
                "on collection",
                "on delivery",
                "cash on",
                "pay in person",
            )
        ) and not _is_excluded(("payment", "pay online"), exclusions_list):
            _add_question(
                "q-payment-scope",
                "payment_method",
                RequirementParameter.FEATURES,
                "Should customers pay online, pay on delivery, or submit enquiries without online payment?",
                PriorityLevel.HIGH,
                ["Scope", "Cost", "Timeline"],
                "Payment method selection determines checkout flow, gateway integration, and compliance scope.",
            )
        if any(k in feat_combined for k in ("booking", "appointment")):
            if not any(k in feat_combined for k in ("auto-confirm", "automatically confirmed", "manual approval", "staff approval")):
                _add_question(
                    "q-booking-approval",
                    "booking_approval",
                    RequirementParameter.FEATURES,
                    "Should booking requests be automatically confirmed or manually approved by staff?",
                    PriorityLevel.HIGH,
                    ["Scope", "Cost", "Delivery expectations"],
                    "Receiving a booking request does not specify whether staff must approve appointments before confirmation.",
                )
            if not any(k in feat_combined for k in ("whatsapp", "sms", "reminder")) and not _is_excluded(
                ("whatsapp", "reminder"), exclusions_list
            ):
                _add_question(
                    "q-booking-reminders",
                    "booking_reminders",
                    RequirementParameter.FEATURES,
                    "Should clients only receive a submission acknowledgement, or do you also want automated appointment reminders?",
                    PriorityLevel.MEDIUM,
                    ["Scope", "Cost"],
                    "Reminder notifications (email, SMS, or WhatsApp) add third-party integration scope.",
                )
        if "gallery" in feat_combined and not any(
            k in feat_combined for k in ("filter", "lightbox", "category", "categories", "masonry")
        ):
            _add_question(
                "q-gallery-behavior",
                "gallery_behavior",
                RequirementParameter.FEATURES,
                "Should the photo gallery include category filters, a lightbox view, or image captions?",
                PriorityLevel.MEDIUM,
                ["Scope", "Delivery expectations"],
                "Clarifying gallery behaviour avoids rework during UI implementation.",
            )

    if _has_confirmed_update_ownership(by_param):
        all_blob = " ".join(
            f"{r.extracted_requirement} {' '.join(_all_quotes(r))}"
            for r in by_param.values()
        ).lower()
        if not any(f in all_blob for f in ("daily", "weekly", "monthly", "occasionally", "real-time", "every day")):
            _add_question(
                "q-update-frequency",
                "update_frequency",
                RequirementParameter.CONTENT_OWNERSHIP,
                "How frequently will product information, pricing, and availability be updated?",
                PriorityLevel.LOW,
                ["Scope", "Delivery expectations"],
                "Update frequency helps determine whether a lightweight editor or full admin workflow is most practical.",
            )

    if contradictions:
        for idx, c_text in enumerate(contradictions):
            c_param = contradiction_parameter(c_text)
            _add_question(
                f"q-contradiction-{idx + 1}",
                f"contradiction_{c_param.value}",
                c_param,
                f"There appears to be a conflicting requirement ({c_param.value.lower()}): {c_text} Which direction should we follow?",
                PriorityLevel.HIGH,
                ["Scope", "Cost", "Timeline"],
                "Contradictory statements must be resolved by the client before scoping or quoting.",
            )

    questions.sort(key=lambda q: _PRIORITY_ORDER[q.priority])
    return questions


def build_project_brief(
    project_summary: str,
    requirements: list[ValidatedRequirement],
    questions: list[ClarificationQuestion],
    exclusions: list[ExplicitExclusion] | None = None,
) -> ProjectBrief:
    """Assemble the structured, editable project brief from validated sub-requirements."""
    confirmed: list[str] = []
    unclear: list[str] = []
    missing: list[str] = []
    excluded: list[str] = [
        f"{e.affected_feature} ({e.scope_or_timeframe}) — Client quote: \"{e.supporting_quote}\""
        for e in (exclusions or [])
    ]

    for req in requirements:
        if req.sub_requirements:
            for sub in req.sub_requirements:
                quotes = _all_quotes(sub)
                quote_str = "; ".join(f'"{q}"' for q in quotes)
                if sub.status == RequirementStatus.CONFIRMED:
                    confirmed.append(
                        f"{req.parameter.value} — {sub.title}: {sub.description} (Client quote: {quote_str})"
                    )
                elif sub.status == RequirementStatus.UNCLEAR:
                    unclear.append(
                        f"{req.parameter.value} — {sub.title}: {sub.description} — {sub.explanation} (Client quote: {quote_str})"
                    )
                else:
                    missing.append(
                        f"{req.parameter.value} — {sub.title}: {sub.explanation}"
                    )
        else:
            quotes = _all_quotes(req)
            quote_str = "; ".join(f'"{q}"' for q in quotes)
            if req.status == RequirementStatus.CONFIRMED:
                confirmed.append(
                    f"{req.parameter.value}: {req.extracted_requirement} (Client quote: {quote_str})"
                )
            elif req.status == RequirementStatus.UNCLEAR:
                unclear.append(
                    f"{req.parameter.value}: {req.extracted_requirement} — {req.explanation} (Client quote: {quote_str})"
                )
            else:
                missing.append(f"{req.parameter.value}: {req.explanation}")

    question_lines = [
        f"[{q.priority.value}] ({q.parameter.value}) {q.question}" for q in questions
    ]

    return ProjectBrief(
        project_overview=project_summary,
        confirmed_requirements=confirmed,
        excluded_requirements=excluded,
        unclear_decisions=unclear,
        missing_information=missing,
        questions_for_client=question_lines,
        human_review_notice=HUMAN_REVIEW_NOTICE,
    )
