# BriefReady

### Clarity Before Commitment.

**Turn informal client requests into structured, evidence-backed project requirements.**

BriefReady is an AI-powered requirements intelligence tool designed for freelance developers and small development teams. It transforms informal client messages into structured project requirements, identifies missing information, flags ambiguous statements and generates prioritised clarification questions before development begins.

Instead of relying on assumptions, BriefReady ensures that every confirmed requirement is backed by the client's original wording.

> **AI understands and suggests. Deterministic code verifies. Humans approve.**

---

## Live Demo

- **Application:** https://brief-ready-two-eta.vercel.app/

BriefReady includes a built-in Demo Mode with a stored bakery project request for deterministic testing without requiring a live AI API call.

---

## The Problem

Client requirements often arrive through informal messages, emails and chat conversations.

A request such as:

"I need a modern website quickly. Keep it simple."

leaves several important questions unanswered:

- What pages are required?
- What functionality is expected?
- What does modern or simple mean?
- Who provides the content?
- What is the budget?
- When is the delivery deadline?
- Who approves the final deliverable?
- What defines project completion?

When developers fill these gaps themselves, incorrect assumptions can lead to scope creep, rework, delays and disagreements.

## The Solution

BriefReady converts unstructured client communication into a reviewable requirements workspace.

It identifies what the client explicitly stated, what remains ambiguous and what information is missing.

### Core Workflow

1. **Input:** Paste a client request or upload a supported text file.
2. **Extract:** Gemini identifies candidate atomic requirements.
3. **Validate:** Python validation checks evidence and semantic consistency.
4. **Classify:** Requirements receive Confirmed, Unclear or Missing statuses.
5. **Review:** Engineers can edit, approve, disapprove or add requirements.
6. **Clarify:** Generate prioritised questions for unresolved decisions.
7. **Generate:** Create a structured project brief and deliverables checklist.

---

## Features

### 1. AI Requirement Extraction
- Processes informal client requests using Gemini.
- Extracts atomic sub-requirements across 10 website evaluation parameters.
- Uses structured JSON output and Pydantic schema validation.

### 2. Three-State Requirement Classification

Each atomic requirement is independently classified:

| Status | Meaning |
|---|---|
| Confirmed | Explicitly stated and sufficiently supported by evidence. |
| Unclear | Mentioned but ambiguous, incomplete or tentative. |
| Missing | Relevant information has not been provided. |

### 3. Evidence-Backed Verification

BriefReady implements a deterministic exact-substring evidence validator.

- Every supporting quote is checked against the original client request.
- Fabricated or unsupported quotes cannot establish a Confirmed requirement.
- Semantic checks help prevent real quotes from being used to support over-broad interpretations.

**Core principle: No supporting quote, no Confirmed.**

### 4. Semantic Validation and Consistency Checks
- Preserves explicit exclusions and negations.
- Identifies constraints and conflicting statements.
- Detects contradictions such as conflicting dates and page counts.
- Filters prompt-injection attempts embedded in client messages.

### 5. Interactive Requirement Review
Engineers can:
- Set final answers for Unclear requirements.
- Add answers to Missing requirements.
- Mark requirements as Not Needed.
- Edit or disapprove extracted requirements.
- Add new requirements manually.

### 6. Assumption Guard

Separates client-stated requirements from AI-generated suggestions.

Unsupported suggestions cannot silently become confirmed project scope, and explicitly excluded features are suppressed.

### 7. Prioritised Clarification Questions
- Generates questions for unresolved requirements.
- Displays the five highest-priority questions first.
- Provides expandable additional questions.
- Supports inline text and date answers.
- Includes one-click copying of questions for clients.

### 8. Live Project Readiness

A readiness indicator tracks outstanding high-priority decisions before project work begins.

### 9. Project Brief and Deliverables Checklist
- Generates a deterministic brief from Confirmed requirements.
- Creates an empty-checkbox deliverables checklist.
- Supports formatted previews, manual editing and clipboard copying.

### 10. Automatic Revalidation

Following user edits and answers, BriefReady recalculates requirement statuses, readiness, clarification questions and the project brief while preserving manual brief edits.

### 11. Evidence Navigation

A sticky Client Request panel highlights supporting text:
- Green solid underline: Confirmed evidence.
- Yellow dashed underline: Unclear evidence.

Clicking highlighted text navigates to the corresponding requirement card.

---

## The 10 Evaluation Parameters

BriefReady evaluates website requests across:

1. Deliverable / Project Type
2. Pages
3. Features
4. Design and Style
5. Content Ownership
6. Hosting and Deployment
7. Deadline
8. Budget
9. Approval Responsibility
10. Definition of Done

Each parameter contains independently classified atomic requirements.

---

## Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | React, Vite, JavaScript |
| Styling | Tailwind CSS |
| Icons | Lucide |
| Backend | Python, FastAPI |
| Validation | Pydantic v2 |
| HTTP Client | httpx |
| AI Model | Gemini 3.5 Flash-Lite |
| Testing | pytest |
| Frontend Hosting | Vercel |
| Backend Hosting | Render |

## Architecture

BriefReady follows a hybrid AI and deterministic validation architecture.

```text
                 CLIENT REQUEST
                       |
                       v
                REACT FRONTEND
                       |
                       v
                 FASTAPI BACKEND
                       |
                       v
                GEMINI LLM API
                       |
                       v
             STRUCTURED EXTRACTION
                       |
                       v
              PYDANTIC VALIDATION
                       |
                       v
           EXACT EVIDENCE VALIDATOR
                       |
                       v
            SEMANTIC VALIDATION
                       |
                       v
              REQUIREMENT ENGINE
                       |
              +--------+--------+
              |                 |
              v                 v
         ASSUMPTION GUARD   CLASSIFICATION
              |                 |
              +--------+--------+
                       |
                       v
             CLARIFICATION ENGINE
                       |
                       v
             PROJECT BRIEF ENGINE
                       |
                       v
              INTERACTIVE REVIEW
```

### Key Backend Components

| Component | Responsibility |
|---|---|
| `llm_service.py` | Gemini API integration and resilient response handling. |
| `schemas.py` | Pydantic models and structured output validation. |
| `evidence_validator.py` | Exact source quote verification. |
| `validation_pipeline.py` | Semantic checks, exclusions, contradictions and prompt-injection filtering. |
| `requirement_engine.py` | Requirement classification and revalidation. |
| `clarification_engine.py` | Clarification question generation and prioritisation. |

The frontend communicates with the FastAPI backend through HTTP APIs. The backend manages model credentials and validation logic.

---

## AI Integration and Reliability

BriefReady uses Gemini 3.5 Flash-Lite through Google's OpenAI-compatible Chat Completions endpoint.

The custom HTTP client implements:

- Up to three automatic retries for transient errors.
- Exponential backoff with jitter.
- `Retry-After` header support.
- Malformed JSON recovery.
- Retry handling for schema-validation failures.
- Explicit error reporting when live AI requests fail.

Live AI failures do not silently switch to Demo Mode.

---

## Getting Started

### Prerequisites

- Python and pip
- Node.js and npm
- Git
- A Gemini API key for live AI analysis

### 1. Clone the Repository

```bash
git clone https://github.com/dyumna11/brief-ready.git
cd brief-ready
```

### 2. Backend Setup

```bash
cd backend

python -m venv .venv
```

Activate the environment:

**macOS / Linux**

```bash
source .venv/bin/activate
```

**Windows**

```bash
.venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Create a `.env` file in the backend directory:

```env
LLM_API_KEY=your_gemini_api_key
```

Use the exact environment variable expected by your backend configuration if it differs.

Start the backend:

```bash
uvicorn main:app --reload
```

If your FastAPI application is located in a package, adjust the import path accordingly.

### 3. Frontend Setup

Open another terminal:

```bash
cd frontend
npm install
```

Create a `.env` file:

```env
VITE_API_BASE_URL=http://localhost:8000
```

Start the development server:

```bash
npm run dev
```

Open the local URL displayed by Vite.

### 4. Running Tests

From the backend directory:

```bash
pytest
```

The project includes 43 automated backend regression and evaluation tests covering extraction, evidence validation, negations, contradictions, prompt injection and brief generation.

---

## Deployment

### Frontend — Vercel

The React/Vite frontend is deployed on Vercel.

Configure:

```env
VITE_API_BASE_URL=https://your-backend-url
```

### Backend — Render

The FastAPI backend is deployed on Render using a Blueprint configuration.

Configure the Gemini API key as a backend environment variable.

Ensure the frontend domain is permitted by the backend CORS configuration.

**Security:** Never expose Gemini API credentials through frontend environment variables or commit `.env` files to GitHub.

---

## Testing and Reliability

The automated test suite covers:

- Structured requirement extraction.
- Exact-substring evidence verification.
- Unsupported and fabricated evidence.
- Negations and explicit exclusions.
- Conflicting dates and page counts.
- Prompt-injection filtering.
- Requirement classification.
- Project brief generation.

The system also supports deterministic Demo Mode for repeatable analysis without live model calls.

---



## Responsible Design

BriefReady is designed around human oversight and evidence traceability.

- Client requests are treated as data, not executable instructions.
- API credentials remain on the backend.
- AI suggestions are separated from client-confirmed requirements.
- Engineers retain control over requirement decisions.
- No client communication is sent automatically.
- No user accounts or server-side project history are currently implemented.

---


*BriefReady aims to reduce assumptions before development begins by making client requirements explicit, reviewable and evidence-backed.*
