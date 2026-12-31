from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from clarification_engine import (
    HUMAN_REVIEW_NOTICE,
    build_project_brief,
    generate_clarification_questions,
)
from llm_service import (
    DEMO_SAMPLE_REQUEST,
    LLMConfigurationError,
    LLMRateLimitError,
    LLMResponseError,
    LLMTimeoutError,
    extract_requirements_with_llm,
    get_demo_extraction,
)
from requirement_engine import evaluate_requirements, revalidate_requirements, run_validation_checks
from validation_pipeline import extract_explicit_exclusions
from schemas import (
    AnalyseRequest,
    AnalyseResponse,
    ClarificationQuestion,
    GenerateQuestionsRequest,
    RequirementStatus,
    RevalidateRequest,
    RevalidateResponse,
)

# Load .env from project root or backend directory if present
_ROOT_ENV = Path(__file__).resolve().parent.parent / ".env"
if _ROOT_ENV.exists():
    load_dotenv(_ROOT_ENV, override=True)
else:
    load_dotenv(override=True)

app = FastAPI(
    title="BriefReady API",
    description="Evidence-backed project brief generator — Clarity Before Commitment.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict[str, object]:
    has_api_key = bool(os.getenv("LLM_API_KEY", "").strip())
    force_demo = os.getenv("BRIEFREADY_DEMO_MODE", "false").lower() == "true"
    return {
        "status": "ok",
        "llm_configured": has_api_key and not force_demo,
        "demo_sample_request": DEMO_SAMPLE_REQUEST,
    }


@app.post("/analyse", response_model=AnalyseResponse)
async def analyse_request(payload: AnalyseRequest) -> AnalyseResponse:
    client_request = payload.client_request.strip()
    if not client_request:
        raise HTTPException(
            status_code=400,
            detail="Client request cannot be empty. Please paste a project request to analyse.",
        )

    force_demo = os.getenv("BRIEFREADY_DEMO_MODE", "false").lower() == "true"
    use_demo = payload.use_demo or force_demo

    if use_demo:
        mode = "demo"
        extraction = get_demo_extraction(client_request)
    else:
        mode = "llm"
        try:
            extraction = await extract_requirements_with_llm(client_request)
        except LLMConfigurationError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        except LLMTimeoutError as exc:
            raise HTTPException(status_code=504, detail=str(exc)) from exc
        except LLMRateLimitError as exc:
            raise HTTPException(status_code=429, detail=str(exc)) from exc
        except LLMResponseError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc

    validated_reqs, suggestions, contradictions = evaluate_requirements(
        client_request, extraction
    )
    completeness_warnings, consistency_warnings, cross_param_recs, validation_issues = run_validation_checks(
        client_request, validated_reqs
    )
    exclusions = extract_explicit_exclusions(client_request, validated_reqs)
    questions = generate_clarification_questions(validated_reqs, contradictions, exclusions)
    brief = build_project_brief(extraction.project_summary, validated_reqs, questions, exclusions)

    all_items = [s for r in validated_reqs for s in r.sub_requirements]
    summary_counts = {
        "confirmed": sum(1 for s in all_items if s.status == RequirementStatus.CONFIRMED),
        "unclear": sum(1 for s in all_items if s.status == RequirementStatus.UNCLEAR),
        "missing": sum(1 for s in all_items if s.status == RequirementStatus.MISSING),
    }

    return AnalyseResponse(
        mode=mode,
        original_request=client_request,
        project_summary=extraction.project_summary,
        summary_counts=summary_counts,
        requirements=validated_reqs,
        unsupported_suggestions=suggestions,
        contradictions=contradictions,
        completeness_warnings=completeness_warnings,
        consistency_warnings=consistency_warnings,
        cross_parameter_recommendations=cross_param_recs,
        validation_issues=validation_issues,
        exclusions=exclusions,
        clarification_questions=questions,
        brief=brief,
        human_review_notice=HUMAN_REVIEW_NOTICE,
    )


@app.post("/generate-questions", response_model=list[ClarificationQuestion])
def generate_questions_endpoint(
    payload: GenerateQuestionsRequest,
) -> list[ClarificationQuestion]:
    return generate_clarification_questions(
        payload.requirements, payload.contradictions
    )


@app.post("/revalidate", response_model=RevalidateResponse)
def revalidate_endpoint(payload: RevalidateRequest) -> RevalidateResponse:
    revalidated_reqs, contradictions = revalidate_requirements(
        payload.client_request, payload.requirements, payload.contradictions
    )
    completeness_warnings, consistency_warnings, cross_param_recs, validation_issues = run_validation_checks(
        payload.client_request, revalidated_reqs
    )
    exclusions = extract_explicit_exclusions(payload.client_request, revalidated_reqs)
    questions = generate_clarification_questions(revalidated_reqs, contradictions, exclusions)
    brief = build_project_brief(
        payload.project_summary or "Revalidated project brief.",
        revalidated_reqs,
        questions,
        exclusions,
    )
    all_items = [s for r in revalidated_reqs for s in r.sub_requirements]
    summary_counts = {
        "confirmed": sum(1 for s in all_items if s.status == RequirementStatus.CONFIRMED),
        "unclear": sum(1 for s in all_items if s.status == RequirementStatus.UNCLEAR),
        "missing": sum(1 for s in all_items if s.status == RequirementStatus.MISSING),
    }
    return RevalidateResponse(
        summary_counts=summary_counts,
        requirements=revalidated_reqs,
        contradictions=contradictions,
        completeness_warnings=completeness_warnings,
        consistency_warnings=consistency_warnings,
        cross_parameter_recommendations=cross_param_recs,
        validation_issues=validation_issues,
        exclusions=exclusions,
        clarification_questions=questions,
        brief=brief,
    )
