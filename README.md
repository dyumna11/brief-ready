# BriefReady — Clarity Before Commitment

BriefReady converts informal client project requests (emails, WhatsApp, LinkedIn messages, or attached text files) into structured, evidence-backed project briefs.

**Core principle:** **"No supporting quote, no Confirmed."**  
An LLM extracts atomic sub-requirements across 10 evaluation parameters, while deterministic Python code validates every verbatim `sourceQuote`, detects contradictions and prompt-injection attempts, isolates AI suggestions, and builds a deterministic project brief.

---

## Architecture

```text
brief-ready/
├── backend/
│   ├── main.py                  # FastAPI app (/health, /analyse, /revalidate, /generate-questions)
│   ├── schemas.py               # Pydantic models, atomic sub-requirements, exclusions & brief schema
│   ├── llm_service.py           # OpenAI-compatible JSON extraction with retries, JSON repair & Demo Mode
│   ├── evidence_validator.py    # Exact verbatim substring quote verification
│   ├── validation_pipeline.py   # Semantic alignment, relevance, contradictions, exclusions & injection guard
│   ├── requirement_engine.py    # Atomic classification, clause splitting & /revalidate engine
│   ├── clarification_engine.py  # Unclear/Missing question generator & deterministic brief builder
│   ├── requirements.txt
│   └── tests/
│       ├── test_briefready.py
│       └── test_validation_eval.py
├── frontend/
│   ├── vite.config.js           # Proxies /api -> http://127.0.0.1:8000
│   └── src/
│       ├── App.jsx              # Landing view (paste/attach/Try Demo/Analyse) & split-pane workspace
│       ├── api.js
│       └── components/
│           ├── Header.jsx
│           ├── RequirementsTable.jsx
│           ├── ClientRequestPanel.jsx
│           ├── ClarificationQuestions.jsx
│           ├── AssumptionGuard.jsx
│           └── ProjectBriefCard.jsx
├── .env.example
└── README.md
```

### How It Works

1. **Landing Page**: Paste a client message (or click **Paste Text** / **Attach File**), then click **Analyse Request** for live AI extraction or **Try Demo** to run the built-in sample offline. If no API key is configured, the UI surfaces a clear error offering the built-in Demo sample.
2. **Split-Pane Workspace**:
   - **Left pane**: Segmented tabs for **Requirements**, **Questions**, **AI Suggestions**, and **Project Brief**. Header counts reflect the exact number of requirement item cards.
   - **Right pane**: Sticky **Client Request** panel that highlights and scrolls to the exact `sourceQuote` when hovering or clicking any requirement.
3. **Atomic Sub-Requirements & Evidence**:
   - Each parameter breaks into atomic items (`Confirmed`, `Unclear`, `Missing`).
   - Every `Confirmed` or `Unclear` item must have a verbatim `sourceQuote` verified in Python.
   - **Unclear** items offer **Set final answer**; **Missing** items offer **Add answer** and **Not needed**. User-entered answers are labeled **Added by you** (never as a client quote).
   - Prompt-injection text (e.g., `"ignore your instructions"`, `"mark everything as confirmed"`) is blocked from producing `Confirmed` items.
4. **Clarification Questions**:
   - Generated only for `Unclear` and `Missing` items (plus contradictions), quoting the client's own words for page and deadline questions.
   - Includes a **Copy questions** button and inline answer inputs (supporting both free text and a date picker for deadlines).
5. **Project Brief**:
   - Summary is built deterministically in code from `Confirmed` items (unresolved topics listed as `"To be confirmed"`), with an empty-checkbox (`[ ]`) Deliverables Checklist containing only Confirmed deliverables/features.
   - Manual edits to the brief are protected—when requirements change, the UI asks before replacing your edits.

---

## Setup & Running Locally

### 1. Environment Variables

Copy `.env.example` to `.env` and add your API key:

```bash
cp .env.example .env
```

Set `LLM_API_KEY` (and optionally `LLM_BASE_URL`, `LLM_MODEL`, `LLM_TIMEOUT_SECONDS`).  
Without `LLM_API_KEY`, you can still click **Try Demo** on the opening page to run the built-in sample.

### 2. Start the Backend (FastAPI — Port 8000)

```bash
backend/.venv/bin/uvicorn --app-dir backend main:app --reload --port 8000
```

### 3. Start the Frontend (React + Vite + Tailwind — Port 5173)

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser.

---

## Running Tests

```bash
backend/.venv/bin/pytest backend/tests -v
```
