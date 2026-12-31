from __future__ import annotations

import re

from schemas import (
    ClarificationQuestion,
    PriorityLevel,
    ProjectBrief,
    RequirementParameter,
    RequirementStatus,
    ValidatedRequirement,
    ValidatedSubRequirement,
)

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
    if any(k in blob for k in ("e-commerce", "ecommerce", "shopping cart", "product pages")):
        return "ecommerce"
    return "general"


def _question_for_sub_requirement(
    param: RequirementParameter,
    sub: ValidatedSubRequirement,
    by_param: dict[RequirementParameter, ValidatedRequirement],
    context: str,
) -> tuple[str, str]:
    title_lower = sub.title.lower()
    combined = f"{sub.title} {sub.description} {' '.join(_all_quotes(sub))}".lower()

    if param == RequirementParameter.FEATURES:
        if any(k in combined for k in ("payment", "checkout", "shopping cart", "cart")):
            return (
                "Should customers complete online payments or submit enquiries?",
                "Online checkout and payment integration significantly expand scope, compliance, and cost compared to an enquiry-only cart.",
            )
        if any(k in combined for k in ("booking", "appointment")):
            return (
                "Should booking requests be automatically confirmed or manually approved by staff?",
                "Automated scheduling vs manual staff approval affects backend workflow and calendar integration.",
            )
        if "gallery" in combined:
            return (
                "Should the photo gallery include category filters, a lightbox view, or image captions?",
                "Clarifying gallery behaviour avoids rework during UI implementation.",
            )
        if sub.status == RequirementStatus.UNCLEAR:
            return (
                f"What exact behaviour is expected for '{sub.title}'?",
                "Clarifying unresolved feature behaviour prevents scope creep.",
            )
        return (
            "Do you need any interactive features beyond static pages (e.g., contact forms, search, or integrations)?",
            "Unstated functional requirements can substantially alter development effort.",
        )

    if param == RequirementParameter.DELIVERABLE_TYPE:
        if "simple" in combined and any(k in combined for k in ("e-commerce", "ecommerce", "cart")):
            return (
                "Are you expecting a lightweight storefront or a custom-built e-commerce store?",
                "Resolving this tension sets the technical architecture and baseline budget.",
            )
        return (
            "Are you expecting a marketing website, a full e-commerce store, or a custom web application?",
            "Defining the core deliverable type determines platform choice and architecture.",
        )

    if param == RequirementParameter.PAGES:
        if context == "booking":
            return (
                "Which specific pages are needed (e.g., Home, Services & Pricing, Booking, About, Contact)?",
                "An agreed sitemap is required to estimate design and build time accurately.",
            )
        if context == "portfolio":
            return (
                "Besides the gallery and about page, are any other pages needed (e.g., Packages/Services, Testimonials, Contact)?",
                "Confirming the full page list prevents late additions during design.",
            )
        if context == "ecommerce" or any(k in combined for k in ("product", "browse", "catalog")):
            return (
                "How many products and categories are expected, and which supporting pages (Home, About, Contact, Policies) are needed?",
                "Product count and sitemap directly impact design, setup, and QA effort.",
            )
        return (
            "Which specific pages or sections should be included at launch?",
            "An agreed sitemap is required to estimate design and build time accurately.",
        )

    if param == RequirementParameter.DESIGN_AND_STYLE:
        if "brand" in title_lower or "logo" in title_lower:
            return (
                "Do you have existing brand guidelines (logo, colours, fonts) or should visual identity be created?",
                "Knowing whether brand assets exist affects design scope and timeline.",
            )
        if "colour" in title_lower or "color" in title_lower or "theme" in title_lower:
            return (
                "Do you have specific colour hex codes or 2–3 reference websites that match your preferred style?",
                "Subjective style or colour preferences need concrete visual references to avoid revisions.",
            )
        return (
            "Do you have existing brand guidelines (logo, colours, fonts) or 2–3 reference websites you like?",
            "Subjective style terms need concrete visual references to avoid costly design revisions.",
        )

    if param == RequirementParameter.CONTENT_OWNERSHIP:
        if "update" in title_lower or "manage" in title_lower or "cms" in title_lower:
            return (
                "Who will manage ongoing content or product updates after launch?",
                "Post-launch update ownership determines whether an admin/CMS workflow is needed.",
            )
        if "image" in combined or "photo" in combined:
            return (
                "Will you also provide written copy and legal pages (Privacy/Terms), or should copywriting be included?",
                "Missing copy is one of the most common causes of website launch delays.",
            )
        return (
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
        if domain_confirmed or ("hosting" in title_lower and "domain" not in title_lower):
            return (
                "Would you like us to recommend and set up hosting and deployment, or do you have a preferred provider?",
                "Hosting setup, SSL, and deployment ownership affect both upfront and recurring costs.",
            )
        if context == "ecommerce":
            return (
                "Do you have a domain and hosting provider, and who will update products and inventory after launch?",
                "Hosting setup and post-launch product/inventory management determine platform choice.",
            )
        if context == "booking":
            return (
                "Do you have a domain and hosting provider, and who will manage service and appointment updates after launch?",
                "Hosting setup and booking administration affect platform selection and maintenance.",
            )
        if context == "portfolio":
            return (
                "Do you have a domain and hosting provider, and how would you like to upload and organise new gallery photos after launch?",
                "Hosting and gallery update workflow determine whether a CMS is needed.",
            )
        return (
            "Do you already have a domain name and hosting provider, or should we set up and manage deployment?",
            "Hosting setup, SSL, and ongoing maintenance affect both upfront and recurring costs.",
        )

    if param == RequirementParameter.DEADLINE:
        return (
            "Is there a specific launch date?",
            "Replacing relative urgency with a concrete target date prevents misaligned delivery expectations.",
        )

    if param == RequirementParameter.BUDGET:
        if sub.status == RequirementStatus.UNCLEAR:
            amount_match = re.search(
                r"([$€£¥₹]\s*\d(?:[\d,]*\d)?(?:\s*[–-]\s*[$€£¥₹]?\s*\d(?:[\d,]*\d)?)?|\b(?:rs\.?|inr)\s*\d(?:[\d,]*\d)?)",
                f"{sub.description} {' '.join(_all_quotes(sub))}",
                re.IGNORECASE,
            )
            budget_ref = amount_match.group(0) if amount_match else "the stated budget"
            return (
                f"Is {budget_ref} a firm ceiling or flexible depending on the final feature set?",
                "Clarifying whether the stated figure is fixed or flexible aligns scope with cost.",
            )
        return (
            "What budget range have you allocated for this project?",
            "Budget alignment ensures proposed technical and design solutions are realistic.",
        )

    if param == RequirementParameter.APPROVAL_RESPONSIBILITY:
        return (
            "Who provides final approval?",
            "Clear approval ownership prevents conflicting feedback and review bottlenecks.",
        )

    # DEFINITION_OF_DONE
    return (
        "What measurable criteria (target devices/browsers, speed, or sign-off checks) define launch readiness?",
        "Explicit completion criteria prevent ambiguity at handover and final invoicing.",
    )


def generate_clarification_questions(
    requirements: list[ValidatedRequirement],
    contradictions: list[str] | None = None,
) -> list[ClarificationQuestion]:
    """
    Generate prioritised, deduplicated clarification questions from unresolved
    sub-requirements while skipping already-Confirmed details.
    """
    by_param: dict[RequirementParameter, ValidatedRequirement] = {
        r.parameter: r for r in requirements
    }
    context = _infer_context(by_param)
    questions: list[ClarificationQuestion] = []
    seen_questions: set[str] = set()

    def _add_question(
        qid: str,
        parameter: RequirementParameter,
        text: str,
        priority: PriorityLevel,
        impact_areas: list[str],
        rationale: str,
    ) -> None:
        normalized = text.strip().lower()
        if normalized in seen_questions:
            return
        seen_questions.add(normalized)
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

            q_counter += 1
            priority, impact_areas = _PRIORITY_MAP.get(
                req.parameter, (PriorityLevel.MEDIUM, ["Scope"])
            )
            if contradictions and req.parameter in (
                RequirementParameter.DELIVERABLE_TYPE,
                RequirementParameter.FEATURES,
            ):
                priority = PriorityLevel.HIGH

            q_text, rationale = _question_for_sub_requirement(req.parameter, sub, by_param, context)
            _add_question(
                f"q-{q_counter}",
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
        if any(k in feat_combined for k in ("shopping cart", "cart")) and not any(
            k in feat_combined for k in ("payment", "stripe", "razorpay", "paypal", "upi", "checkout")
        ):
            _add_question(
                "q-payment-scope",
                RequirementParameter.FEATURES,
                "Should customers complete online payments or submit enquiries?",
                PriorityLevel.HIGH,
                ["Scope", "Cost", "Timeline"],
                "Online payment processing was not requested; confirming checkout vs enquiry-only cart drives architecture and cost.",
            )
        if any(k in feat_combined for k in ("booking", "appointment")):
            if not any(k in feat_combined for k in ("auto-confirm", "automatically confirmed", "manual approval", "staff approval")):
                _add_question(
                    "q-booking-approval",
                    RequirementParameter.FEATURES,
                    "Should booking requests be automatically confirmed or manually approved by staff?",
                    PriorityLevel.HIGH,
                    ["Scope", "Cost", "Delivery expectations"],
                    "Receiving a booking request does not specify whether staff must approve appointments before confirmation.",
                )
            if not any(k in feat_combined for k in ("whatsapp", "sms", "reminder")):
                _add_question(
                    "q-booking-reminders",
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
                RequirementParameter.FEATURES,
                "Should the photo gallery include category filters, a lightbox view, or image captions?",
                PriorityLevel.MEDIUM,
                ["Scope", "Delivery expectations"],
                "Clarifying gallery behaviour avoids rework during UI implementation.",
            )

    questions.sort(key=lambda q: _PRIORITY_ORDER[q.priority])
    return questions


def build_project_brief(
    project_summary: str,
    requirements: list[ValidatedRequirement],
    questions: list[ClarificationQuestion],
) -> ProjectBrief:
    """Assemble the structured, editable project brief from validated sub-requirements."""
    confirmed: list[str] = []
    unclear: list[str] = []
    missing: list[str] = []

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
        unclear_decisions=unclear,
        missing_information=missing,
        questions_for_client=question_lines,
        human_review_notice=HUMAN_REVIEW_NOTICE,
    )
