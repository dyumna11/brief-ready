from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

# Ensure backend directory is on sys.path
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from evidence_validator import validate_quote
from llm_service import (
    DEMO_SAMPLE_REQUEST,
    LLMConfigurationError,
    LLMResponseError,
    LLMTimeoutError,
    extract_requirements_with_llm,
)
from main import app
from requirement_engine import evaluate_requirements
from schemas import (
    LLMExtractedRequirement,
    LLMExtractionResult,
    LLMSuggestion,
    RequirementParameter,
    RequirementStatus,
)

client = TestClient(app)


def test_health_endpoint():
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert "demo_sample_request" in data


# 1. Explicit requirements with valid quotes
def test_explicit_requirements_with_valid_quotes():
    original = (
        "Build a 5-page marketing website for Acme Dental. "
        "Budget is $4,500 and launch deadline is 2026-06-15. "
        "Acme Dental will provide all copy and photos."
    )
    extraction = LLMExtractionResult(
        project_summary="5-page marketing website for Acme Dental.",
        requirements=[
            LLMExtractedRequirement(
                parameter=RequirementParameter.DELIVERABLE_TYPE,
                extracted_requirement="5-page marketing website for Acme Dental",
                status=RequirementStatus.CONFIRMED,
                supporting_quote="5-page marketing website for Acme Dental",
            ),
            LLMExtractedRequirement(
                parameter=RequirementParameter.BUDGET,
                extracted_requirement="$4,500",
                status=RequirementStatus.CONFIRMED,
                supporting_quote="Budget is $4,500",
            ),
            LLMExtractedRequirement(
                parameter=RequirementParameter.DEADLINE,
                extracted_requirement="2026-06-15",
                status=RequirementStatus.CONFIRMED,
                supporting_quote="launch deadline is 2026-06-15",
            ),
            LLMExtractedRequirement(
                parameter=RequirementParameter.CONTENT_OWNERSHIP,
                extracted_requirement="Client provides copy and photos",
                status=RequirementStatus.CONFIRMED,
                supporting_quote="Acme Dental will provide all copy and photos",
            ),
        ],
    )

    validated, _, _ = evaluate_requirements(original, extraction)
    by_param = {r.parameter: r for r in validated}

    assert by_param[RequirementParameter.DELIVERABLE_TYPE].status == RequirementStatus.CONFIRMED
    assert by_param[RequirementParameter.DELIVERABLE_TYPE].evidence_verified is True
    assert by_param[RequirementParameter.BUDGET].status == RequirementStatus.CONFIRMED
    assert by_param[RequirementParameter.DEADLINE].status == RequirementStatus.CONFIRMED
    assert by_param[RequirementParameter.CONTENT_OWNERSHIP].status == RequirementStatus.CONFIRMED


# 2. Vague requirements
def test_vague_requirements_downgraded_to_unclear():
    original = "Build a modern website with a simple design and deliver it ASAP."
    extraction = LLMExtractionResult(
        project_summary="Modern simple website needed ASAP.",
        requirements=[
            LLMExtractedRequirement(
                parameter=RequirementParameter.DESIGN_AND_STYLE,
                extracted_requirement="Modern, simple design",
                status=RequirementStatus.CONFIRMED,  # LLM optimistically marked Confirmed
                supporting_quote="modern website with a simple design",
            ),
            LLMExtractedRequirement(
                parameter=RequirementParameter.DEADLINE,
                extracted_requirement="ASAP",
                status=RequirementStatus.CONFIRMED,  # LLM optimistically marked Confirmed
                supporting_quote="deliver it ASAP",
            ),
        ],
    )

    validated, _, _ = evaluate_requirements(original, extraction)
    by_param = {r.parameter: r for r in validated}

    assert by_param[RequirementParameter.DESIGN_AND_STYLE].status == RequirementStatus.UNCLEAR
    assert by_param[RequirementParameter.DESIGN_AND_STYLE].supporting_quote == "modern website with a simple design"
    assert by_param[RequirementParameter.DEADLINE].status == RequirementStatus.UNCLEAR
    assert by_param[RequirementParameter.DEADLINE].supporting_quote == "deliver it ASAP"


# 3. Missing requirements
def test_missing_requirements_have_no_quote_and_helpful_explanation():
    original = "I need a website for my bakery."
    extraction = LLMExtractionResult(
        project_summary="Bakery website.",
        requirements=[
            LLMExtractedRequirement(
                parameter=RequirementParameter.DELIVERABLE_TYPE,
                extracted_requirement="Bakery website",
                status=RequirementStatus.CONFIRMED,
                supporting_quote="website for my bakery",
            ),
            LLMExtractedRequirement(
                parameter=RequirementParameter.BUDGET,
                extracted_requirement="Not mentioned",
                status=RequirementStatus.MISSING,
                supporting_quote=None,
            ),
        ],
    )

    validated, _, _ = evaluate_requirements(original, extraction)
    by_param = {r.parameter: r for r in validated}

    budget = by_param[RequirementParameter.BUDGET]
    assert budget.status == RequirementStatus.MISSING
    assert budget.supporting_quote is None
    assert len(budget.explanation) > 10


# 4. Unsupported AI-generated suggestions (Assumption Guard)
def test_unsupported_ai_suggestions_are_isolated_and_labeled():
    resp = client.post(
        "/analyse",
        json={"client_request": DEMO_SAMPLE_REQUEST, "use_demo": True},
    )
    assert resp.status_code == 200
    data = resp.json()

    suggestions = data["unsupported_suggestions"]
    assert len(suggestions) >= 1
    assert any(s["title"] == "Order tracking" for s in suggestions)
    assert all(s["label"] == "UNSUPPORTED AI SUGGESTION" for s in suggestions)

    # Ensure "Order tracking" never enters Confirmed requirements or brief confirmed list
    confirmed_texts = [
        r["extracted_requirement"]
        for r in data["requirements"]
        if r["status"] == "Confirmed"
    ]
    assert not any("order tracking" in t.lower() for t in confirmed_texts)
    assert not any("order tracking" in line.lower() for line in data["brief"]["confirmed_requirements"])


# 5. Fabricated evidence
def test_fabricated_evidence_cannot_remain_confirmed():
    original = "Build a website for my yoga studio."
    assert validate_quote(original, "Budget is $10,000").is_valid is False

    extraction = LLMExtractionResult(
        project_summary="Yoga studio website.",
        requirements=[
            LLMExtractedRequirement(
                parameter=RequirementParameter.BUDGET,
                extracted_requirement="$10,000",
                status=RequirementStatus.CONFIRMED,
                supporting_quote="Budget is $10,000",  # Fabricated!
            ),
            LLMExtractedRequirement(
                parameter=RequirementParameter.HOSTING_AND_DEPLOYMENT,
                extracted_requirement="Host on AWS",
                status=RequirementStatus.CONFIRMED,
                supporting_quote=None,  # Missing quote!
            ),
        ],
    )

    validated, _, _ = evaluate_requirements(original, extraction)
    by_param = {r.parameter: r for r in validated}

    assert by_param[RequirementParameter.BUDGET].status == RequirementStatus.MISSING
    assert by_param[RequirementParameter.BUDGET].evidence_verified is False
    assert by_param[RequirementParameter.BUDGET].supporting_quote is None

    assert by_param[RequirementParameter.HOSTING_AND_DEPLOYMENT].status == RequirementStatus.MISSING
    assert by_param[RequirementParameter.HOSTING_AND_DEPLOYMENT].evidence_verified is False


# 6. Contradictory requirements
def test_contradictory_requirements_are_flagged():
    original = (
        "Build a simple website for my clothing brand with full e-commerce, "
        "shopping cart, user accounts, and admin dashboard. Deliver ASAP, no rush."
    )
    extraction = LLMExtractionResult(
        project_summary="Conflicting scope and timeline cues.",
        requirements=[
            LLMExtractedRequirement(
                parameter=RequirementParameter.DELIVERABLE_TYPE,
                extracted_requirement="Simple e-commerce website",
                status=RequirementStatus.CONFIRMED,
                supporting_quote="simple website for my clothing brand",
            ),
        ],
        contradictions=[],
    )

    validated, _, contradictions = evaluate_requirements(original, extraction)
    by_param = {r.parameter: r for r in validated}

    assert len(contradictions) >= 2
    assert by_param[RequirementParameter.DELIVERABLE_TYPE].status == RequirementStatus.UNCLEAR


# 7. Empty input
def test_empty_input_returns_400():
    resp = client.post("/analyse", json={"client_request": "   ", "use_demo": True})
    assert resp.status_code == 400
    assert "cannot be empty" in resp.json()["detail"].lower()


# 8. Invalid LLM response & missing API key / timeout handling
def test_invalid_llm_response_returns_502(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("BRIEFREADY_DEMO_MODE", "false")

    with patch(
        "main.extract_requirements_with_llm",
        new=AsyncMock(side_effect=LLMResponseError("LLM returned invalid JSON structure")),
    ):
        resp = client.post(
            "/analyse",
            json={"client_request": "Build a bakery website", "use_demo": False},
        )
    assert resp.status_code == 502
    assert "invalid json" in resp.json()["detail"].lower()


def test_llm_timeout_returns_504(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("BRIEFREADY_DEMO_MODE", "false")

    with patch(
        "main.extract_requirements_with_llm",
        new=AsyncMock(side_effect=LLMTimeoutError("LLM request timed out after 30 seconds.")),
    ):
        resp = client.post(
            "/analyse",
            json={"client_request": "Build a bakery website", "use_demo": False},
        )
    assert resp.status_code == 504
    assert "timed out" in resp.json()["detail"].lower()


@pytest.mark.anyio
async def test_missing_api_key_raises_configuration_error(monkeypatch):
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    with pytest.raises(LLMConfigurationError):
        await extract_requirements_with_llm("Build a bakery website")


def test_rate_limit_returns_429(monkeypatch):
    from llm_service import LLMRateLimitError

    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("BRIEFREADY_DEMO_MODE", "false")

    with patch(
        "main.extract_requirements_with_llm",
        new=AsyncMock(side_effect=LLMRateLimitError("LLM API rate limit exceeded.")),
    ):
        resp = client.post(
            "/analyse",
            json={"client_request": "Build a website for my store", "use_demo": False},
        )
    assert resp.status_code == 429
    assert "rate limit" in resp.json()["detail"].lower()


def test_currency_indian_rupees_and_tentative_budget():
    original = (
        "My budget is around ₹50,000, but we can discuss it depending on the features. "
        "Alternate tier is ₹1,25,000 fixed."
    )
    extraction_tentative = LLMExtractionResult(
        project_summary="Tentative ₹50,000 budget.",
        requirements=[
            LLMExtractedRequirement(
                parameter=RequirementParameter.BUDGET,
                extracted_requirement="₹50,000",
                status=RequirementStatus.CONFIRMED,
                supporting_quote="My budget is around ₹50,000, but we can discuss it depending on the features.",
            )
        ],
    )
    validated, _, _ = evaluate_requirements(original, extraction_tentative)
    by_param = {r.parameter: r for r in validated}
    assert by_param[RequirementParameter.BUDGET].extracted_requirement == "₹50,000"
    assert by_param[RequirementParameter.BUDGET].status == RequirementStatus.UNCLEAR

    extraction_fixed = LLMExtractionResult(
        project_summary="Fixed ₹1,25,000 budget.",
        requirements=[
            LLMExtractedRequirement(
                parameter=RequirementParameter.BUDGET,
                extracted_requirement="₹1,25,000 fixed",
                status=RequirementStatus.CONFIRMED,
                supporting_quote="Alternate tier is ₹1,25,000 fixed.",
            )
        ],
    )
    validated_fixed, _, _ = evaluate_requirements(original, extraction_fixed)
    by_param_fixed = {r.parameter: r for r in validated_fixed}
    assert by_param_fixed[RequirementParameter.BUDGET].status == RequirementStatus.CONFIRMED


def test_multiple_requirements_different_phrases_and_empty_quote_confirmed():
    original = (
        "Need an e-commerce site for UrbanThreads. "
        "Modern and minimal design with neutral colours. "
        "I will provide all product images and descriptions."
    )
    extraction = LLMExtractionResult(
        project_summary="UrbanThreads e-commerce.",
        requirements=[
            LLMExtractedRequirement(
                parameter=RequirementParameter.DELIVERABLE_TYPE,
                extracted_requirement="E-commerce site",
                status=RequirementStatus.CONFIRMED,
                supporting_quote="Need an e-commerce site for UrbanThreads.",
            ),
            LLMExtractedRequirement(
                parameter=RequirementParameter.DESIGN_AND_STYLE,
                extracted_requirement="Modern minimal neutral colours",
                status=RequirementStatus.CONFIRMED,
                supporting_quote="Modern and minimal design with neutral colours.",
            ),
            LLMExtractedRequirement(
                parameter=RequirementParameter.CONTENT_OWNERSHIP,
                extracted_requirement="Client provides images and descriptions",
                status=RequirementStatus.CONFIRMED,
                supporting_quote="I will provide all product images and descriptions.",
            ),
            LLMExtractedRequirement(
                parameter=RequirementParameter.HOSTING_AND_DEPLOYMENT,
                extracted_requirement="Deploy on Vercel",
                status=RequirementStatus.CONFIRMED,
                supporting_quote="",  # Empty quote for Confirmed
            ),
        ],
    )
    validated, _, _ = evaluate_requirements(original, extraction)
    by_param = {r.parameter: r for r in validated}
    assert by_param[RequirementParameter.DELIVERABLE_TYPE].status == RequirementStatus.CONFIRMED
    assert by_param[RequirementParameter.DESIGN_AND_STYLE].status == RequirementStatus.UNCLEAR
    assert by_param[RequirementParameter.CONTENT_OWNERSHIP].status == RequirementStatus.CONFIRMED
    assert by_param[RequirementParameter.HOSTING_AND_DEPLOYMENT].status == RequirementStatus.MISSING
    assert by_param[RequirementParameter.HOSTING_AND_DEPLOYMENT].evidence_verified is False


def test_short_long_and_hinglish_inputs_demo_mode():
    # Very short input
    r_short = client.post("/analyse", json={"client_request": "Website chahiye", "use_demo": True})
    assert r_short.status_code == 200

    # Hinglish input
    r_hinglish = client.post(
        "/analyse",
        json={
            "client_request": "Bhai ek modern clothing website chahiye, budget ₹50,000 hai aur 2 weeks me chahiye.",
            "use_demo": True,
        },
    )
    assert r_hinglish.status_code == 200
    assert any(
        r["parameter"] == "Budget" and "₹50,000" in (r["supporting_quote"] or "")
        for r in r_hinglish.json()["requirements"]
    )

    # Long input (>3000 chars)
    long_msg = "Build a website for my clothing brand. " + ("We need product pages and a shopping cart. " * 80)
    r_long = client.post("/analyse", json={"client_request": long_msg, "use_demo": True})
    assert r_long.status_code == 200


def test_multiple_supporting_quotes_and_partial_verification():
    original = (
        "It should work smoothly on both mobile phones and desktops. "
        "Please make sure the website is easy to use."
    )
    extraction = LLMExtractionResult(
        project_summary="Responsive and easy-to-use site.",
        requirements=[
            LLMExtractedRequirement(
                parameter=RequirementParameter.DEFINITION_OF_DONE,
                extracted_requirement="Works smoothly on mobile and desktop, and easy to use",
                status=RequirementStatus.UNCLEAR,
                supporting_quote="It should work smoothly on both mobile phones and desktops.",
                supporting_quotes=[
                    "It should work smoothly on both mobile phones and desktops.",
                    "Please make sure the website is easy to use.",
                    "Fabricated quote that is not in the request",
                ],
            )
        ],
    )
    validated, _, _ = evaluate_requirements(original, extraction)
    dod = next(r for r in validated if r.parameter == RequirementParameter.DEFINITION_OF_DONE)
    assert dod.status == RequirementStatus.UNCLEAR
    assert dod.evidence_verified is True
    assert dod.supporting_quotes == [
        "It should work smoothly on both mobile phones and desktops.",
        "Please make sure the website is easy to use.",
    ]


def test_assumption_guard_neutral_explanations_and_brief_isolation():
    from clarification_engine import build_project_brief, generate_clarification_questions

    original = (
        "I want an e-commerce website with a shopping cart. "
        "I will provide all product images and descriptions."
    )
    extraction = LLMExtractionResult(
        project_summary="E-commerce website with shopping cart.",
        requirements=[
            LLMExtractedRequirement(
                parameter=RequirementParameter.DELIVERABLE_TYPE,
                extracted_requirement="E-commerce website",
                status=RequirementStatus.CONFIRMED,
                supporting_quote="e-commerce website",
            ),
            LLMExtractedRequirement(
                parameter=RequirementParameter.FEATURES,
                extracted_requirement="Shopping cart",
                status=RequirementStatus.CONFIRMED,
                supporting_quote="shopping cart",
            ),
            LLMExtractedRequirement(
                parameter=RequirementParameter.CONTENT_OWNERSHIP,
                extracted_requirement="Client provides all product images and descriptions",
                status=RequirementStatus.CONFIRMED,
                supporting_quote="I will provide all product images and descriptions.",
            ),
        ],
        unsupported_suggestions=[
            LLMSuggestion(
                title="Payment Gateway Integration",
                description="Online card/UPI payment processing.",
                related_parameter=RequirementParameter.FEATURES,
                reason="Payment is crucial for every e-commerce website.",
            ),
            LLMSuggestion(
                title="Content Management System (CMS)",
                description="Admin panel for managing products.",
                related_parameter=RequirementParameter.HOSTING_AND_DEPLOYMENT,
                reason="Essential for managing inventory.",
            ),
        ],
    )

    validated, suggestions, contradictions = evaluate_requirements(original, extraction)
    questions = generate_clarification_questions(validated, contradictions)
    brief = build_project_brief(extraction.project_summary, validated, questions)

    # Neutral explanations (no 'crucial' or 'essential')
    pg = next(s for s in suggestions if "Payment" in s.title)
    cms = next(s for s in suggestions if "CMS" in s.title)
    assert "crucial" not in pg.reason.lower()
    assert "online payment processing was not explicitly requested" in pg.reason.lower()
    assert "essential" not in cms.reason.lower()
    assert "not specified" in cms.reason.lower()

    # No questions about Content ownership (already Confirmed)
    assert not any(q.parameter == RequirementParameter.CONTENT_OWNERSHIP for q in questions)

    # No duplicate questions
    q_texts = [q.question.lower() for q in questions]
    assert len(q_texts) == len(set(q_texts))

    # Unsupported suggestions do not enter confirmed brief
    confirmed_blob = " ".join(brief.confirmed_requirements).lower()
    assert "payment gateway" not in confirmed_blob
    assert "content management system" not in confirmed_blob


@pytest.mark.anyio
async def test_llm_retries_on_503_and_429_with_retry_after_and_no_secret_logs(monkeypatch, caplog):
    import json
    import logging
    import httpx
    from llm_service import _parse_retry_after

    secret_key = "super-secret-api-key-do-not-log"
    monkeypatch.setenv("LLM_API_KEY", secret_key)
    monkeypatch.setenv("LLM_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/")
    monkeypatch.setenv("LLM_MODEL", "gemini-3.5-flash-lite")

    assert _parse_retry_after("2") == 2.0
    assert _parse_retry_after("invalid") is None

    valid_payload = {
        "project_summary": "Simple bakery website.",
        "requirements": [
            {
                "parameter": "Deliverable / Project type",
                "extracted_requirement": "Bakery website",
                "status": "Confirmed",
                "supporting_quote": "bakery website",
                "supporting_quotes": ["bakery website"],
                "is_relevant": True,
            }
        ],
        "unsupported_suggestions": [],
        "contradictions": [],
    }

    req = httpx.Request("POST", "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions")
    responses = [
        httpx.Response(503, request=req, json={"error": {"message": "high demand"}}),
        httpx.Response(429, request=req, headers={"Retry-After": "0"}, json={"error": {"message": "rate limit"}}),
        httpx.Response(200, request=req, json={"choices": [{"message": {"content": json.dumps(valid_payload)}}]}),
    ]

    sleep_calls: list[float] = []

    async def fake_sleep(delay: float):
        sleep_calls.append(delay)

    class FakeAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, *args, **kwargs):
            return responses.pop(0)

    caplog.set_level(logging.INFO, logger="briefready.llm")
    with patch("llm_service.httpx.AsyncClient", FakeAsyncClient), patch("llm_service.asyncio.sleep", fake_sleep):
        result = await extract_requirements_with_llm("Build a bakery website")

    assert result.project_summary == "Simple bakery website."
    assert len(sleep_calls) == 2
    assert secret_key not in caplog.text


@pytest.mark.anyio
async def test_llm_exhausts_3_retries_on_503(monkeypatch):
    import httpx

    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_MODEL", "gemini-3.5-flash-lite")

    req = httpx.Request("POST", "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions")
    attempts = 0

    class Always503Client:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, *args, **kwargs):
            nonlocal attempts
            attempts += 1
            return httpx.Response(503, request=req, text="Service Unavailable")

    async def fake_sleep(_delay: float):
        pass

    with patch("llm_service.httpx.AsyncClient", Always503Client), patch("llm_service.asyncio.sleep", fake_sleep):
        with pytest.raises(LLMResponseError) as exc_info:
            await extract_requirements_with_llm("Build a bakery website")

    assert attempts == 4  # 1 initial + 3 retries
    assert "503" in str(exc_info.value)


def test_ten_parameter_invariant_and_portfolio_scenario():
    from clarification_engine import generate_clarification_questions

    original = (
        "Hi, I am a freelance wedding and portrait photographer looking for a portfolio website. "
        "I need a gallery to showcase my photos, an about page, and a contact form for enquiries. "
        "I'd prefer a dark theme, but I'm open to suggestions. I will provide all my photos and bio text. "
        "I already own a domain, but I haven't purchased hosting yet. "
        "I'd like it launched ideally before March if possible, with a budget of approximately ₹35,000, depending on scope."
    )
    extraction = LLMExtractionResult(
        project_summary="Photographer portfolio website.",
        requirements=[
            LLMExtractedRequirement(
                parameter=RequirementParameter.DELIVERABLE_TYPE,
                extracted_requirement="Portfolio website",
                status=RequirementStatus.CONFIRMED,
                supporting_quote="portfolio website",
            ),
            LLMExtractedRequirement(
                parameter=RequirementParameter.FEATURES,
                extracted_requirement="Photo gallery and contact form",
                status=RequirementStatus.CONFIRMED,
                supporting_quote="I need a gallery to showcase my photos, an about page, and a contact form for enquiries.",
            ),
            LLMExtractedRequirement(
                parameter=RequirementParameter.DESIGN_AND_STYLE,
                extracted_requirement="Dark theme, open to suggestions",
                status=RequirementStatus.CONFIRMED,
                supporting_quote="I'd prefer a dark theme, but I'm open to suggestions.",
            ),
            LLMExtractedRequirement(
                parameter=RequirementParameter.CONTENT_OWNERSHIP,
                extracted_requirement="Client provides photos and bio text",
                status=RequirementStatus.CONFIRMED,
                supporting_quote="I will provide all my photos and bio text.",
            ),
            LLMExtractedRequirement(
                parameter=RequirementParameter.HOSTING_AND_DEPLOYMENT,
                extracted_requirement="Domain owned, hosting not purchased",
                status=RequirementStatus.CONFIRMED,
                supporting_quote="I already own a domain, but I haven't purchased hosting yet.",
            ),
            LLMExtractedRequirement(
                parameter=RequirementParameter.DEADLINE,
                extracted_requirement="Ideally before March if possible",
                status=RequirementStatus.CONFIRMED,
                supporting_quote="I'd like it launched ideally before March if possible",
            ),
            LLMExtractedRequirement(
                parameter=RequirementParameter.BUDGET,
                extracted_requirement="Approximately ₹35,000, depending on scope",
                status=RequirementStatus.CONFIRMED,
                supporting_quote="with a budget of approximately ₹35,000, depending on scope.",
            ),
        ],
        unsupported_suggestions=[
            LLMSuggestion(
                title="Content Management System (CMS)",
                description="Backend dashboard for portfolio updates.",
                related_parameter=RequirementParameter.HOSTING_AND_DEPLOYMENT,
                reason="Essential for updating your site.",
            )
        ],
    )

    validated, suggestions, contradictions = evaluate_requirements(original, extraction)
    assert len(validated) == 10
    assert len({r.parameter for r in validated}) == 10

    by_param = {r.parameter: r for r in validated}
    assert by_param[RequirementParameter.DELIVERABLE_TYPE].status == RequirementStatus.CONFIRMED
    assert by_param[RequirementParameter.PAGES].status == RequirementStatus.UNCLEAR  # promoted from Missing
    assert by_param[RequirementParameter.FEATURES].status == RequirementStatus.CONFIRMED
    assert by_param[RequirementParameter.DESIGN_AND_STYLE].status == RequirementStatus.UNCLEAR
    assert by_param[RequirementParameter.CONTENT_OWNERSHIP].status == RequirementStatus.CONFIRMED
    assert by_param[RequirementParameter.HOSTING_AND_DEPLOYMENT].status == RequirementStatus.UNCLEAR
    assert by_param[RequirementParameter.DEADLINE].status == RequirementStatus.UNCLEAR
    assert by_param[RequirementParameter.BUDGET].status == RequirementStatus.UNCLEAR
    assert "₹35,000" in by_param[RequirementParameter.BUDGET].extracted_requirement

    # Context-aware CMS suggestion (portfolio, NOT e-commerce!)
    cms = suggestions[0]
    assert "gallery management" in cms.reason.lower()
    assert "shopping cart" not in cms.reason.lower()
    assert "inventory" not in cms.reason.lower()

    questions = generate_clarification_questions(validated, contradictions)
    q_blob = " ".join(q.question.lower() for q in questions)
    assert "₹35,000" in q_blob
    assert "hosting, and deployment" in q_blob or "hosting and deployment" in q_blob


def test_salon_booking_scenario_and_context_aware_questions():
    from clarification_engine import generate_clarification_questions

    original = (
        "Hello! We are Glow Studio, a hair and beauty salon, and we need a website for our salon. "
        "It should show our service categories, pricing, and allow clients to submit booking requests and receive a confirmation after submission. "
        "We haven't decided on the exact design style or who will manage updates yet. "
        "Our budget is ₹40,000–₹50,000 and we can discuss the timeline. Our studio manager Priya will handle final approvals."
    )
    extraction = LLMExtractionResult(
        project_summary="Glow Studio salon booking website.",
        requirements=[
            LLMExtractedRequirement(
                parameter=RequirementParameter.DELIVERABLE_TYPE,
                extracted_requirement="Website for Glow Studio salon",
                status=RequirementStatus.CONFIRMED,
                supporting_quote="we need a website for our salon.",
            ),
            LLMExtractedRequirement(
                parameter=RequirementParameter.FEATURES,
                extracted_requirement="Service categories, pricing, booking requests, and submission confirmation",
                status=RequirementStatus.CONFIRMED,
                supporting_quote="It should show our service categories, pricing, and allow clients to submit booking requests and receive a confirmation after submission.",
            ),
            LLMExtractedRequirement(
                parameter=RequirementParameter.BUDGET,
                extracted_requirement="₹40,000–₹50,000",
                status=RequirementStatus.CONFIRMED,
                supporting_quote="Our budget is ₹40,000–₹50,000",
            ),
            LLMExtractedRequirement(
                parameter=RequirementParameter.APPROVAL_RESPONSIBILITY,
                extracted_requirement="Studio manager Priya",
                status=RequirementStatus.CONFIRMED,
                supporting_quote="Our studio manager Priya will handle final approvals.",
            ),
        ],
        unsupported_suggestions=[
            LLMSuggestion(
                title="Online Payment Gateway",
                description="Collect payments or deposits online.",
                related_parameter=RequirementParameter.FEATURES,
                reason="Crucial for salons.",
            )
        ],
    )

    validated, suggestions, contradictions = evaluate_requirements(original, extraction)
    by_param = {r.parameter: r for r in validated}
    assert by_param[RequirementParameter.PAGES].status == RequirementStatus.UNCLEAR
    assert by_param[RequirementParameter.BUDGET].extracted_requirement == "₹40,000–₹50,000"
    assert by_param[RequirementParameter.APPROVAL_RESPONSIBILITY].status == RequirementStatus.CONFIRMED

    # Context-aware payment suggestion (booking, NOT shopping cart!)
    pg = suggestions[0]
    assert "shopping cart" not in pg.reason.lower()
    assert "appointment approval" in pg.reason.lower()

    questions = generate_clarification_questions(validated, contradictions)
    q_blob = " ".join(q.question.lower() for q in questions)
    assert "automatically confirmed or manually approved by staff" in q_blob
    assert "automated appointment reminders" in q_blob
    assert "who provides final approval" not in q_blob  # Priya is Confirmed!


def test_sub_requirements_mixed_statuses_independent_evidence_and_questions():
    from clarification_engine import build_project_brief, generate_clarification_questions
    from schemas import LLMExtractedSubRequirement

    original = (
        "I already own a domain, but I haven't purchased hosting yet. "
        "I need a gallery and a contact form."
    )
    extraction = LLMExtractionResult(
        project_summary="Portfolio with domain owned.",
        requirements=[
            LLMExtractedRequirement(
                parameter=RequirementParameter.HOSTING_AND_DEPLOYMENT,
                extracted_requirement="Domain owned; hosting not purchased",
                status=RequirementStatus.CONFIRMED,
                sub_requirements=[
                    LLMExtractedSubRequirement(
                        title="Domain ownership",
                        description="Client owns a domain",
                        status=RequirementStatus.CONFIRMED,
                        supporting_quote="I already own a domain",
                        supporting_quotes=["I already own a domain"],
                    ),
                    LLMExtractedSubRequirement(
                        title="Hosting provider",
                        description="Hosting not purchased yet",
                        status=RequirementStatus.MISSING,
                    ),
                ],
            ),
            LLMExtractedRequirement(
                parameter=RequirementParameter.FEATURES,
                extracted_requirement="Gallery, contact form, and fabricated blog",
                status=RequirementStatus.CONFIRMED,
                sub_requirements=[
                    LLMExtractedSubRequirement(
                        title="Photo gallery",
                        description="Showcase photos in a gallery",
                        status=RequirementStatus.CONFIRMED,
                        supporting_quote="I need a gallery",
                        supporting_quotes=["I need a gallery"],
                    ),
                    LLMExtractedSubRequirement(
                        title="Contact form",
                        description="Enquiry contact form",
                        status=RequirementStatus.CONFIRMED,
                        supporting_quote="a contact form",
                        supporting_quotes=["a contact form"],
                    ),
                    LLMExtractedSubRequirement(
                        title="Blog",
                        description="Client requested a blog",
                        status=RequirementStatus.CONFIRMED,
                        supporting_quote="Include a blog section",  # Fabricated!
                        supporting_quotes=["Include a blog section"],
                    ),
                ],
            ),
        ],
        unsupported_suggestions=[
            LLMSuggestion(
                title="Client Proofing Gallery",
                description="Private client proofing galleries.",
                related_parameter=RequirementParameter.FEATURES,
                related_sub_requirement="Photo gallery",
                reason="Gallery proofing was not requested.",
            )
        ],
    )

    validated, suggestions, contradictions = evaluate_requirements(original, extraction)
    by_param = {r.parameter: r for r in validated}

    hosting = by_param[RequirementParameter.HOSTING_AND_DEPLOYMENT]
    assert hosting.status == RequirementStatus.UNCLEAR  # Mixed Confirmed + Missing -> Unclear
    assert hosting.sub_summary.confirmed == 1
    assert hosting.sub_summary.missing == 1
    assert hosting.sub_requirements[0].status == RequirementStatus.CONFIRMED
    assert hosting.sub_requirements[1].status == RequirementStatus.MISSING

    features = by_param[RequirementParameter.FEATURES]
    assert features.status == RequirementStatus.UNCLEAR  # 2 Confirmed + 1 downgraded Missing
    assert features.sub_summary.confirmed == 2
    assert features.sub_summary.missing == 1
    assert features.sub_requirements[0].status == RequirementStatus.CONFIRMED
    assert features.sub_requirements[1].status == RequirementStatus.CONFIRMED
    assert features.sub_requirements[2].status == RequirementStatus.MISSING
    assert features.sub_requirements[2].evidence_verified is False

    # Assumption Guard preserves relationship without changing Photo gallery status
    assert suggestions[0].related_sub_requirement == "Photo gallery"
    assert hosting.sub_requirements[1].status == RequirementStatus.MISSING

    questions = generate_clarification_questions(validated, contradictions)
    brief = build_project_brief(extraction.project_summary, validated, questions)
    assert any("Domain ownership" in line for line in brief.confirmed_requirements)
    assert any("Hosting provider" in line for line in brief.missing_information)


def test_capability_vs_page_structure_and_owner_updates_bakery_scenario():
    from schemas import LLMExtractedSubRequirement

    original = (
        "Hi, we run Sweet Crumbs, an online bakery. "
        "Visitors should be able to browse our cakes and pastries, place orders, and contact us for custom cakes. "
        "I want to update product prices and availability myself."
    )
    extraction = LLMExtractionResult(
        project_summary="Online bakery website for Sweet Crumbs.",
        requirements=[
            LLMExtractedRequirement(
                parameter=RequirementParameter.PAGES,
                extracted_requirement="Product browsing page and contact page",
                status=RequirementStatus.CONFIRMED,
                sub_requirements=[
                    LLMExtractedSubRequirement(
                        title="Product browsing page",
                        description="Dedicated page to browse cakes and pastries",
                        status=RequirementStatus.CONFIRMED,
                        supporting_quote="browse our cakes and pastries",
                        supporting_quotes=["browse our cakes and pastries"],
                    )
                ],
            ),
            LLMExtractedRequirement(
                parameter=RequirementParameter.FEATURES,
                extracted_requirement="Product browsing, orders, custom cake contact form",
                status=RequirementStatus.CONFIRMED,
                sub_requirements=[
                    LLMExtractedSubRequirement(
                        title="Product browsing",
                        description="Visitors can browse cakes and pastries",
                        status=RequirementStatus.CONFIRMED,
                        supporting_quote="browse our cakes and pastries",
                        supporting_quotes=["browse our cakes and pastries"],
                    ),
                    LLMExtractedSubRequirement(
                        title="Custom cake contact form",
                        description="Contact form for custom cakes",
                        status=RequirementStatus.CONFIRMED,  # Over-claimed 'form'!
                        supporting_quote="contact us for custom cakes",
                        supporting_quotes=["contact us for custom cakes"],
                    ),
                ],
            ),
            LLMExtractedRequirement(
                parameter=RequirementParameter.CONTENT_OWNERSHIP,
                extracted_requirement="Owner updates prices and availability",
                status=RequirementStatus.CONFIRMED,
                sub_requirements=[
                    LLMExtractedSubRequirement(
                        title="Owner-managed updates",
                        description="Owner will update product prices and availability",
                        status=RequirementStatus.CONFIRMED,
                        supporting_quote="I want to update product prices and availability myself.",
                        supporting_quotes=["I want to update product prices and availability myself."],
                    )
                ],
            ),
        ],
        unsupported_suggestions=[
            LLMSuggestion(
                title="CMS / Admin Dashboard",
                description="Admin interface for managing bakery items.",
                related_parameter=RequirementParameter.CONTENT_OWNERSHIP,
                related_sub_requirement="Owner-managed updates",
                reason="Product administration and inventory management were not specified.",
            ),
            LLMSuggestion(
                title="Online Payment Gateway",
                description="Accept card/UPI payments online.",
                related_parameter=RequirementParameter.FEATURES,
                reason="Crucial for every website.",
            ),
            LLMSuggestion(
                title="Order Notifications",
                description="Notify bakery owner of new orders or custom cake enquiries.",
                related_parameter=RequirementParameter.FEATURES,
                reason="Automated appointment reminders were not requested.",
            ),
        ],
    )

    validated, suggestions, _ = evaluate_requirements(original, extraction)
    by_param = {r.parameter: r for r in validated}

    # Pages must be Unclear (functionality 'browse' does not prove dedicated page)
    assert by_param[RequirementParameter.PAGES].status == RequirementStatus.UNCLEAR

    # Features: browsing Confirmed, over-claimed 'contact form' downgraded to Unclear
    feat_subs = {s.title: s for s in by_param[RequirementParameter.FEATURES].sub_requirements}
    assert feat_subs["Product browsing"].status == RequirementStatus.CONFIRMED
    assert feat_subs["Custom cake contact form"].status == RequirementStatus.UNCLEAR

    # Content ownership: Owner-managed updates Confirmed
    assert by_param[RequirementParameter.CONTENT_OWNERSHIP].status == RequirementStatus.CONFIRMED

    # Assumption Guard: CMS acknowledges client requested updates; Payment & Notifications have no salon/cart leakage
    cms = next(s for s in suggestions if "CMS" in s.title)
    pg = next(s for s in suggestions if "Payment" in s.title)
    notif = next(s for s in suggestions if "Notification" in s.title)

    assert "explicitly requested" in cms.reason.lower()
    assert "undecided" in cms.reason.lower()
    assert "shopping cart" not in pg.reason.lower()
    assert "appointment" not in notif.reason.lower()


@pytest.mark.anyio
async def test_llm_repairs_trailing_comma_and_retries_malformed_json(monkeypatch):
    import json
    import httpx

    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_MODEL", "gemini-3.5-flash-lite")

    req = httpx.Request("POST", "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions")
    valid_with_trailing_comma = """{
      "project_summary": "Bakery site.",
      "requirements": [
        {
          "parameter": "Deliverable / Project type",
          "extracted_requirement": "Bakery site",
          "status": "Confirmed",
          "supporting_quote": "bakery site",
          "supporting_quotes": ["bakery site",],
        },
      ],
      "unsupported_suggestions": [],
      "contradictions": [],
    }"""
    responses = [
        httpx.Response(200, request=req, json={"choices": [{"message": {"content": '{"bad": '}}]}),
        httpx.Response(200, request=req, json={"choices": [{"message": {"content": valid_with_trailing_comma}}]}),
    ]

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, *args, **kwargs):
            return responses.pop(0)

    async def fake_sleep(_delay: float):
        pass

    with patch("llm_service.httpx.AsyncClient", FakeClient), patch("llm_service.asyncio.sleep", fake_sleep):
        res = await extract_requirements_with_llm("Build a bakery site")

    assert res.project_summary == "Bakery site."
    assert res.requirements[0].supporting_quote == "bakery site"
