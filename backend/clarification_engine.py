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
    if any(k in blob for k in ("e-commerce", "ecommerce", "shopping cart", "product pages")):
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
        quote_prefix = f'You mentioned "{sub.supporting_quote}" — ' if sub.supporting_quote else ""
        if context == "booking":
            return (
                "pages_sitemap",
                f"{quote_prefix}which specific pages are needed (e.g., Home, Services & Pricing, Booking, About, Contact)?",
                "An agreed sitemap is required to estimate design and build time accurately.",
            )
        if context == "portfolio":
            return (
                "pages_sitemap",
                f"{quote_prefix}besides the gallery and about page, are any other pages needed (e.g., Packages/Services, Testimonials, Contact)?",
                "Confirming the full page list prevents late additions during design.",
            )
        if context == "ecommerce" or any(k in combined for k in ("product", "browse", "catalog")):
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
                    f"{quote_prefix}approximately how many products are expected, and are there any additional categories or standalone pages needed beyond what you mentioned?",
                    "Product count and explicit page list determine catalog structure, design, and QA effort.",
                )
            return (
                "pages_sitemap",
                f"{quote_prefix}how many products and categories are expected, and which additional pages (not already implied) are needed?",
                "Product count and explicit sitemap directly impact design, setup, and QA effort.",
            )
        return (
            "pages_sitemap",
            f"{quote_prefix}which specific pages or sections should be included at launch?",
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
        if sub.supporting_quote:
            return (
                "deadline_target",
                f'You mentioned "{sub.supporting_quote}" — what is your specific target launch date or timeframe?',
                "Replacing relative urgency with a concrete target date prevents misaligned delivery expectations.",
            )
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

    contradiction_params = {contradiction_parameter(c) for c in (contradictions or [])}
    if contradictions:
        for idx, c_text in enumerate(contradictions):
            c_param = contradiction_parameter(c_text)
            topic = (
                "pages_sitemap"
                if c_param == RequirementParameter.PAGES
                else "deadline_target"
                if c_param == RequirementParameter.DEADLINE
                else f"contradiction_{c_param.value}"
            )
            _add_question(
                f"q-contradiction-{idx + 1}",
                topic,
                c_param,
                f"There appears to be a conflicting requirement ({c_param.value.lower()}): {c_text} Which direction should we follow?",
                PriorityLevel.HIGH,
                ["Scope", "Cost", "Timeline"],
                "Contradictory statements must be resolved by the client before scoping or quoting.",
            )

    q_counter = 0
    for req in requirements:
        if req.parameter in contradiction_params and req.parameter in (
            RequirementParameter.PAGES,
            RequirementParameter.DEADLINE,
        ):
            continue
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

    questions.sort(key=lambda q: _PRIORITY_ORDER[q.priority])
    return questions


def _format_item(title: str, description: str) -> str:
    t = (title or "").strip()
    d = (description or "").strip()
    if not d or d.lower() == t.lower():
        return t
    return f"{t}: {d}"


def _build_deterministic_overview(requirements: list[ValidatedRequirement]) -> str:
    """
    Build the project brief overview in plain sentences using only Confirmed items,
    never broadening client wording or repeating a title as its description.
    """
    by_param = {r.parameter: r for r in requirements}
    sentences: list[str] = []

    def _confirmed_labels(param: RequirementParameter) -> list[str]:
        req = by_param.get(param)
        if not req:
            return []
        labels: list[str] = []
        for s in req.sub_requirements:
            if s.status == RequirementStatus.CONFIRMED:
                val = (s.description or "").strip()
                if val and val.lower() != s.title.strip().lower():
                    labels.append(val)
                else:
                    labels.append(s.title.strip())
        return labels

    deliverables = _confirmed_labels(RequirementParameter.DELIVERABLE_TYPE)
    if deliverables:
        sentences.append(f"This project covers {', '.join(deliverables)}.")

    pages = _confirmed_labels(RequirementParameter.PAGES)
    if pages:
        sentences.append(f"Confirmed pages include {', '.join(pages)}.")

    features = _confirmed_labels(RequirementParameter.FEATURES)
    if features:
        sentences.append(f"Confirmed features include {', '.join(features)}.")

    design = _confirmed_labels(RequirementParameter.DESIGN_AND_STYLE)
    if design:
        sentences.append(f"Confirmed design preferences: {', '.join(design)}.")

    content = _confirmed_labels(RequirementParameter.CONTENT_OWNERSHIP)
    if content:
        sentences.append(f"Confirmed content arrangements: {', '.join(content)}.")

    hosting = _confirmed_labels(RequirementParameter.HOSTING_AND_DEPLOYMENT)
    if hosting:
        sentences.append(f"Confirmed hosting details: {', '.join(hosting)}.")

    deadlines = _confirmed_labels(RequirementParameter.DEADLINE)
    if deadlines:
        sentences.append(f"Confirmed dates: {', '.join(deadlines)}.")

    budgets = _confirmed_labels(RequirementParameter.BUDGET)
    if budgets:
        sentences.append(f"Confirmed budget: {', '.join(budgets)}.")

    approvals = _confirmed_labels(RequirementParameter.APPROVAL_RESPONSIBILITY)
    if approvals:
        sentences.append(f"Final approval: {', '.join(approvals)}.")

    dod = _confirmed_labels(RequirementParameter.DEFINITION_OF_DONE)
    if dod:
        sentences.append(f"Completion criteria: {', '.join(dod)}.")

    if not sentences:
        sentences.append("No requirements have been confirmed yet.")

    unresolved_params = [
        r.parameter.value
        for r in requirements
        if any(s.status != RequirementStatus.CONFIRMED for s in (r.sub_requirements or []))
    ]
    if unresolved_params:
        sentences.append(f"Still to be confirmed: {', '.join(unresolved_params)}.")

    return " ".join(sentences)


def format_client_questions_message(questions: list[ClarificationQuestion]) -> str:
    """Format a short, polite message to the client with numbered clarification questions."""
    if not questions:
        return "Hi! Everything looks clear and we are ready to get started."
    lines = [
        "Hi! Thanks for sharing your project details. Before we get started, could you please clarify a few quick points?",
        "",
    ]
    for idx, q in enumerate(questions, start=1):
        lines.append(f"{idx}. {q.question}")
    lines.extend(["", "Once we have these details, we can finalise the scope and timeline. Thanks!"])
    return "\n".join(lines)


def compute_readiness_status(questions: list[ClarificationQuestion]) -> tuple[bool, int, str]:
    """Return (is_ready, high_priority_needed, status_line)."""
    high_needed = sum(1 for q in questions if q.priority == PriorityLevel.HIGH)
    if high_needed == 0:
        return True, 0, "Ready to start"
    noun = "answer" if high_needed == 1 else "answers"
    return False, high_needed, f"Not ready to start: {high_needed} high-priority {noun} needed"


def build_project_brief(
    project_summary: str,
    requirements: list[ValidatedRequirement],
    questions: list[ClarificationQuestion],
    exclusions: list[ExplicitExclusion] | None = None,
) -> ProjectBrief:
    """Assemble the structured, editable project brief deterministically from validated sub-requirements."""
    deliverables: list[str] = []
    confirmed: list[str] = []
    unclear: list[str] = []
    missing: list[str] = []
    excluded: list[str] = [
        f"{e.affected_feature} ({e.scope_or_timeframe}) — Client quote: \"{e.supporting_quote}\""
        for e in (exclusions or [])
    ]

    deliverable_params = {
        RequirementParameter.DELIVERABLE_TYPE,
        RequirementParameter.PAGES,
        RequirementParameter.FEATURES,
    }

    for req in requirements:
        if req.sub_requirements:
            for sub in req.sub_requirements:
                quotes = _all_quotes(sub)
                quote_str = "; ".join(f'"{q}"' for q in quotes)
                is_exclusion = any(
                    w in f"{sub.title} {sub.description}".lower()
                    for w in ("exclusion", "excluded:", "do not want", "prohibited:")
                )
                item_label = _format_item(sub.title, sub.description)
                if sub.status == RequirementStatus.CONFIRMED:
                    source_tag = "Added by you" if sub.added_by_user else f"Client quote: {quote_str}"
                    confirmed.append(
                        f"{req.parameter.value} — {item_label} ({source_tag})"
                    )
                    if req.parameter in deliverable_params and not is_exclusion:
                        deliverables.append(f"[ ] {item_label}")
                elif sub.status == RequirementStatus.UNCLEAR:
                    unclear.append(
                        f"{req.parameter.value} — {item_label} [To be confirmed] (Client quote: {quote_str})"
                    )
                else:
                    missing.append(
                        f"{req.parameter.value} — {sub.title}: To be confirmed"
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
                    f"{req.parameter.value}: {req.extracted_requirement} [To be confirmed] (Client quote: {quote_str})"
                )
            else:
                missing.append(f"{req.parameter.value}: To be confirmed")

    question_lines = [
        f"[{q.priority.value}] ({q.parameter.value}) {q.question}" for q in questions
    ]

    deterministic_overview = _build_deterministic_overview(requirements)

    return ProjectBrief(
        project_overview=deterministic_overview,
        deliverables_checklist=deliverables,
        confirmed_requirements=confirmed,
        excluded_requirements=excluded,
        unclear_decisions=unclear,
        missing_information=missing,
        questions_for_client=question_lines,
        human_review_notice=HUMAN_REVIEW_NOTICE,
    )
