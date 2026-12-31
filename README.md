# BriefReady — Clarity Before Commitment

BriefReady converts informal client project requests (emails, WhatsApp, LinkedIn messages) into structured, evidence-backed project briefs.

**Core differentiator:** **"No supporting quote, no Confirmed."**  
An LLM extracts candidate requirements, while deterministic Python code validates every supporting quote against the original client message and keeps AI-generated suggestions strictly isolated.

---

## Architecture

```text
brief-ready/
├── backend/
│   ├── main.py                  # FastAPI app (/health, /analyse, /generate-questions)
│   ├── schemas.py               # Pydantic models & 10 website requirement parameters
│   ├── llm_service.py           # OpenAI-compatible JSON extraction + offline Demo Mode
│   ├── evidence_validator.py    # Exact substring quote verification
│   ├── requirement_engine.py    # Deterministic classification, vague-term & contradiction guards
│   ├── clarification_engine.py  # Prioritised question generator & draft brief builder
│   ├── requirements.txt
│   └── tests/
│       └── test_briefready.py   # Pytest suite (evidence, Assumption Guard, errors)
├── frontend/
│   ├── vite.config.js           # Proxies /api -> http://127.0.0.1:8000
│   └── src/
│       ├── App.jsx
│       ├── api.js
│       └── components/
│           ├── Header.jsx
│           ├── SummaryCards.jsx
│           ├── RequirementsTable.jsx
│           ├── AssumptionGuard.jsx
│           ├── ClarificationQuestions.jsx
│           └── ProjectBriefCard.jsx
├── .env.example
└── README.md
```

### How It Works

1. **Extraction (`llm_service.py`)**: Sends the client message to an OpenAI-compatible `/chat/completions` endpoint with structured JSON output, or uses deterministic offline **Demo Mode** when no API key is configured.
2. **Schema Validation (`schemas.py`)**: Validates the extracted payload with Pydantic across 10 website evaluation parameters:
   - Deliverable / Project type
   - Pages
   - Features
   - Design and style
   - Content ownership
   - Hosting and deployment
   - Deadline
   - Budget
   - Approval responsibility
   - Definition of done / Completion criteria
3. **Evidence Validation (`evidence_validator.py`)**: Verifies that every `supporting_quote` is a verbatim substring of the original client request. Exact quote matching confirms the text exists, not that the semantic interpretation is complete—human review remains essential.
4. **Deterministic Rule Engine (`requirement_engine.py`)**:
   - Downgrades any requirement without a valid verbatim quote so it can never remain `Confirmed`.
   - Downgrades subjective/vague phrasing (e.g., `"ASAP"`, `"modern"`, `"simple"`) to `Unclear`.
   - Flags scope/timeline contradictions.
   - Isolates AI-proposed features (e.g., `"Order tracking"`) in **Assumption Guard** with `UNSUPPORTED AI SUGGESTION`.
5. **Clarification & Brief (`clarification_engine.py`)**: Generates gap-specific questions prioritised by impact on Scope, Cost, Timeline, and Delivery expectations, and builds an editable draft brief.

---

## Setup & Running Locally

### 1. Environment Variables (Optional for Demo Mode)

Copy `.env.example` to `.env` if you want to connect a live LLM API:

```bash
cp .env.example .env
```

Set `LLM_API_KEY` (and optionally `LLM_BASE_URL`, `LLM_MODEL`, `LLM_TIMEOUT_SECONDS`).  
If `LLM_API_KEY` is omitted, BriefReady automatically runs in **Demo Mode** with a built-in sample request.

### 2. Start the Backend (FastAPI)

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

Or from the project root without activating the venv:

```bash
backend/.venv/bin/uvicorn --app-dir backend main:app --reload --port 8000
```

### 3. Start the Frontend (React + Vite + Tailwind)

In a second terminal from the project root:

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser.

---

## Running Tests

From the project root:

```bash
backend/.venv/bin/pytest backend/tests -v
```
