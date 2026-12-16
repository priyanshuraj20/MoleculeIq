# MoleculeIQ

### AI-Powered Pharmaceutical Research & Drug Repurposing Platform

MoleculeIQ is a multi-agent pharmaceutical intelligence platform that automates drug molecule research and repurposing discovery. Given a generic compound or brand medicine name, MoleculeIQ normalizes the drug entity, executes five specialized research agents in parallel, computes an honest provenance-aware Opportunity Score (0–100), streams live progress via Server-Sent Events (SSE), and generates C-suite PDF and JSON dossiers.

---

## Core Capabilities

### 1. Multi-Agent Parallel Orchestration
- Runs **5 specialized domain agents** concurrently via a **LangGraph `StateGraph`** (for REST/PDF/JSON) and an **`asyncio` SSE fan-out pipeline** (for live UI streaming).
- Isolates per-agent failures using state reducers (`Annotated[List[str], operator.add]`) and strict execution timeouts.

### 2. Drug Name Normalization & Input Gate
- **Non-Pharmaceutical Gate:** Rejects non-drug inputs (`Water`, `Air`, `Sugar`, `Placebo`) before running any agent.
- **4-Layer Synonym Resolver:** Strips dosage/formulation suffixes (e.g., `Dolo650` → `Dolo`, `Ketoroldt` → `Ketorol`), checks known brand mappings (`Tylenol` / `Dolo` → `Paracetamol`, `Ozempic` → `Semaglutide`), queries **PubChem PUG-REST** and **openFDA**, and falls back to **Google Gemini** for unknown regional medicine names.

### 3. Real-Time Biomedical & Regulatory Intelligence
- **Clinical Trials:** Live study phases, recruitment status, and NCT records from **ClinicalTrials.gov API v2**.
- **Scientific Literature:** Peer-reviewed publications, abstracts, and citation counts from **Europe PMC REST API**.
- **Regulatory Market Signals:** Live FDA-approved applications, sponsors, and therapeutic classes from **openFDA Drugs@FDA** (with clearly tagged simulated baseline fallback only when unavailable).
- **Patent Filings:** Live patent identifiers from **PubChem Patents (WIPO / USPTO)**, explicitly labeled `Expiry Unverified` when legal expiry is not confirmed.
- **Drug Repurposing Discovery:** Identifies candidate new indications using **Open Targets Platform GraphQL** and **ChEMBL REST**, excludes known/approved indications via normalized **EFO / MONDO** ontology IDs, and attaches live NCT/PMID supporting evidence.

### 4. Provenance-Aware Deterministic Scoring & Reports
- **Zero-LLM Scoring:** Computes a reproducible **0–100 Opportunity Score** (`Market 30%`, `Clinical 25%`, `Patent 25%`, `Literature 20%`), excluding simulated/unverified commercial estimates from verified score calculations.
- **Grounded Narrative Synthesis:** Uses **Google Gemini** (`gemini-flash-lite-latest`) with deterministic fallbacks for repurposing explanations, executive summaries, and formulation suggestions.
- **On-Demand Exports:** Generates multi-page corporate **PDF reports (ReportLab)** and structured **JSON** exports in memory.

### 5. Interactive Dashboard & Caching
- **React + Vite + Tailwind CSS UI:** Tabbed research workspace with live SSE timeline, repurposing cards, formulation suggestions, and cold-start `/health` wake-up handling.
- **Upstash Redis Caching:** 24-hour TTL (`moleculeiq:report:{canonical}`) with transparent in-memory fallback.
- **Authentication:** Email/password authentication (`PBKDF2-HMAC-SHA256`) with dual **HS256 JWT Access & Refresh tokens** (`HttpOnly` cookies + Bearer auto-refresh) and user persistence in **Supabase PostgreSQL** (with in-memory fallback).

---

## System Architecture

```mermaid
flowchart TD
    User["User (React + Vite SPA)"] -->|"Email / Password"| Auth["POST /api/auth/login & /register"]
    Auth --> Supa["Supabase PostgreSQL (public.users)"]
    User -->|"Molecule or Brand Query"| Gate["Non-Pharmaceutical Gate & SynonymResolver"]
    Gate --> Cache{"Upstash Redis Cache Hit?"}
    Cache -->|"Yes"| Cached["Return Cached Dossier"]
    Cache -->|"No"| Orch["Parallel 5-Agent Fan-Out (LangGraph / SSE asyncio)"]

    Orch --> A1["ClinicalTrialsAgent"]
    Orch --> A2["LiteratureAgent"]
    Orch --> A3["MarketAgent"]
    Orch --> A4["PatentAgent"]
    Orch --> A5["RepurposingAgent"]

    A1 --> S1["ClinicalTrials.gov API v2"]
    A2 --> S2["Europe PMC REST API"]
    A3 --> S3["openFDA Drugs@FDA"]
    A4 --> S4["PubChem Patents (WIPO/USPTO)"]
    A5 --> S5["Open Targets + ChEMBL + Gemini"]

    A1 & A2 & A3 & A4 & A5 --> Agg["AggregationService & ScoringService (0-100)"]
    Agg --> Out["Tabbed Workspace / ReportLab PDF / JSON Export"]
```

---

## Research Pipeline Execution Flow

```mermaid
flowchart LR
    Q["Query: e.g., Dolo650 or Metformin"] --> V{"Valid Drug?"}
    V -->|"Water / Air"| R["400 Rejected"]
    V -->|"Valid"| N["SynonymResolver (Regex → Dict → PubChem → openFDA → Gemini)"]
    N --> C{"Redis Hit?"}
    C -->|"Yes"| Done["Stream Cached Result"]
    C -->|"No"| P["5 Parallel Agents (Clinical, Literature, Market, Patent, Repurposing)"]
    P --> Ag["Aggregation & Honest Provenance Scoring"]
    Ag --> Ex["Gemini Synthesis & ReportLab PDF / JSON"]
    Ex --> UI["SSE Stream to React Dashboard"]
```

---

## Agent Roles

### 1. `ClinicalTrialsAgent`
- **Purpose:** Searches and maps active/completed clinical trials and study phases.
- **Tools & Sources:** `ClinicalTrialsClient` → **ClinicalTrials.gov API v2** (`/api/v2/studies`).
- **Output:** `ClinicalDomain` (`nct_id`, `title`, `status`, `phases`, `conditions`, `lead_sponsor`).

### 2. `LiteratureAgent`
- **Purpose:** Mines peer-reviewed biomedical literature and citation metrics.
- **Tools & Sources:** `EuropePMCClient` → **Europe PMC REST API** (`/webservices/rest/search`).
- **Output:** `LiteratureDomain` (`pmid`, `doi`, `title`, `authors`, `journal`, `citation_count`).

### 3. `MarketAgent`
- **Purpose:** Retrieves verified FDA regulatory approval counts, sponsors, and therapeutic classes.
- **Tools & Sources:** `MarketRepository` → **openFDA Drugs@FDA** (baseline market size/CAGR fallback is strictly tagged `simulated` and excluded from verified scoring).
- **Output:** `MarketInsightsDomain` (`competitor_count`, `therapeutic_area`, `provenance`).

### 4. `PatentAgent`
- **Purpose:** Retrieves registered patent identifiers across global jurisdictions.
- **Tools & Sources:** `PatentRepository` → **PubChem PUG-View Patents** (WIPO / USPTO / EPO identifiers, labeled `Expiry Unverified` when legal status/expiry is not confirmed).
- **Output:** `PatentLandscapeDomain` (`patent_number`, `jurisdiction`, `status`, `fto_summary`).

### 5. `RepurposingAgent`
- **Purpose:** Discovers novel candidate disease indications for existing molecules.
- **Tools & Sources:** **Open Targets GraphQL** + **ChEMBL REST** (targets/MoA), **EFO/MONDO** ontology filtering, parallel **ClinicalTrials + Europe PMC** evidence lookup, **Google Gemini** (2-sentence synthesis with deterministic fallback), and **Redis** caching.
- **Output:** `RepurposingDomain` (top 5 ranked `RepurposingCandidate` records with NCT/PMID links).

---

## Technology Stack

| Layer | Technologies |
|---|---|
| **Backend** | Python, FastAPI, Uvicorn, LangGraph, Pydantic, httpx, ReportLab |
| **Frontend** | React 19, Vite 8, Tailwind CSS v4, React Router, Axios, Lucide Icons |
| **LLM & NLP** | Google Gemini REST API (`gemini-flash-lite-latest`) with deterministic fallbacks |
| **Authentication** | Email/Password (`PBKDF2-HMAC-SHA256`), PyJWT (Access + Refresh Tokens), HttpOnly Cookies |
| **Database & Cache** | Supabase PostgreSQL (`public.users`), Upstash Redis (24h TTL + in-memory fallback) |
| **External APIs** | ClinicalTrials.gov v2, Europe PMC, Open Targets GraphQL, ChEMBL, openFDA, PubChem |
| **Streaming** | Server-Sent Events (SSE) |

---

## Project Structure

```text
MoleculeIQ/
├── backend/
│   ├── scripts/
│   │   └── create_users_table.sql      # Supabase PostgreSQL schema for users
│   ├── tests/
│   │   └── test_p0_integrity.py        # Unit tests for market provenance & patent accuracy
│   ├── src/app/
│   │   ├── main.py                     # FastAPI gateway, CORS, /health
│   │   ├── agents/                     # Clinical, Literature, Market, Patent, Repurposing
│   │   ├── api/                        # /research, /stream, /medical-suggestion
│   │   ├── auth/                       # JWT access/refresh, PBKDF2 auth & dependencies
│   │   ├── core/                       # Settings & environment configuration
│   │   ├── domain/                     # Dataclass domain entities & AgentState
│   │   ├── infrastructure/             # HTTP clients, Redis client, Supabase & API repositories
│   │   ├── orchestrator/               # Parallel LangGraph StateGraph (builder, nodes, graph)
│   │   └── services/                   # Synonym, Aggregation, Scoring, Report, PDF, JSON, Cache
│   └── requirements.txt
└── frontend/
    ├── src/
    │   ├── auth/                       # AuthContext, AuthButton, ProtectedRoute
    │   ├── components/                 # Overview, Opportunity, Repurposing, Timeline, Report UI
    │   ├── config/                     # API base URL & timeout configuration
    │   ├── hooks/                      # useResearch SSE lifecycle hook
    │   ├── pages/                      # LandingPage, ResearchPage, MedicalSuggestionPage, ReportPage
    │   └── services/                   # apiClient, researchService, pdfService
    └── package.json
```

---

## Environment Variables

### Backend (`backend/.env`)
```env
APP_NAME=MoleculeIQ API
APP_ENV=development
DEBUG=True
PORT=8000
HOST=0.0.0.0
CORS_ORIGINS=http://localhost:5173,http://localhost:3000
JWT_SECRET_KEY=your-production-super-secret-jwt-key
JWT_ACCESS_EXPIRE_MINUTES=30
JWT_REFRESH_EXPIRE_DAYS=7
SUPABASE_URL=https://your-supabase-project.supabase.co
SUPABASE_KEY=your-supabase-anon-key
REDIS_URL=rediss://default:your-upstash-token@your-instance.upstash.io:6379
REDIS_TTL_SECONDS=86400
GEMINI_API_KEY=your-gemini-api-key
GEMINI_MODEL=gemini-flash-lite-latest
```

### Frontend (`frontend/.env`)
```env
VITE_API_BASE_URL=http://127.0.0.1:8000
```

---

## Getting Started

### 1. Backend
```bash
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1   # Windows (or source venv/bin/activate on Linux/macOS)
pip install -r requirements.txt
uvicorn app.main:app --app-dir src --reload --port 8000
```

### 2. Run Backend Tests
```bash
cd backend
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -v
```

### 3. Frontend
```bash
cd frontend
npm install
npm run dev
```

---

## API Overview

| Method | Endpoint | Protection | Description |
|---|---|---|---|
| `GET` | `/health` | Public | Health check endpoint |
| `POST` | `/api/auth/register` | Public | Registers user & issues access + refresh JWTs |
| `POST` | `/api/auth/login` | Public | Verifies credentials & issues access + refresh JWTs |
| `POST` | `/api/auth/refresh` | Refresh JWT | Rotates refresh token & issues new access JWT |
| `GET` | `/api/auth/me` | JWT | Returns current authenticated user profile |
| `POST` | `/api/auth/logout` | Public | Clears `access_token` & `refresh_token` cookies |
| `POST` | `/api/research` | JWT | Executes parallel LangGraph pipeline for a molecule |
| `GET` | `/api/v1/research/stream` | JWT | Streams real-time 5-agent progress via SSE |
| `GET` | `/api/v1/medical-suggestion/` | JWT | Returns curated / Gemini formulation suggestions |
| `POST` | `/api/research/json` | JWT | Generates structured JSON research export |
| `GET` | `/api/research/pdf` | JWT | Generates C-suite ReportLab PDF report |

---

## License

Distributed under the MIT License.
