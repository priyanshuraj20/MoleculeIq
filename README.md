# MoleculeIQ

**Multi-Agent Pharmaceutical Research & Drug Repurposing Platform**

MoleculeIQ automates molecule due diligence by normalizing a drug or brand name, running 5 specialized research agents in parallel across public biomedical APIs, calculating an auditable 0–100 opportunity score, and exporting C-suite PDF/JSON reports.

---

## Problem

Evaluating a single drug molecule for R&D or repurposing requires manually checking multiple disconnected databases — clinical trials, research papers, FDA approvals, patent filings, and target-disease associations. Analysts also have to map brand names (like *Dolo650* or *Ozempic*) to generic compounds and separate verified facts from estimates, which takes hours per molecule.

---

## Solution

- **4-Layer Drug Normalization & Gate:** Blocks non-drug inputs (*Water*, *Air*, *Sugar*) upfront, strips dosage suffixes (*Dolo650* → *Paracetamol*), resolves brand mappings via dictionary, PubChem, and openFDA, and falls back to Gemini only when needed.
- **Parallel 5-Agent Execution:** Queries ClinicalTrials.gov, Europe PMC, openFDA, PubChem Patents, and Open Targets/ChEMBL concurrently with per-agent timeouts and live Server-Sent Events (SSE) progress.
- **Provenance-Aware Deterministic Scoring (0–100):** Scores Market (`30%`), Clinical (`25%`), Patent/FTO (`25%`), and Literature (`20%`) using pure Python rules (zero LLM calls). Simulated or unavailable domains are excluded from the verified score and reflected in a Confidence Score (`0–100%`).
- **Grounded Reports & Exports:** Uses Gemini Flash (`temperature=0.2`) with a deterministic rule-based fallback to generate 8-section executive summaries, plus in-memory ReportLab PDF and JSON exports.

---

## Impact

- **Faster Research:** Replaces 5 separate manual portal lookups with a single parallel pipeline and real-time SSE status tracking.
- **Lower API & LLM Overhead:** Rejects invalid inputs before agents run and caches completed dossiers in Upstash Redis (`24-hour TTL`) to skip repeat calls.
- **Transparent & Reproducible Scores:** Every point in the 0–100 score is logged with its exact rule and data source (`Verified`, `Simulated`, or `No Data`), preventing AI hallucinations in scoring.
- **Graceful Degradation:** Continues operating even if Gemini, Upstash Redis, or Supabase is temporarily unavailable via built-in deterministic and in-memory fallbacks.

---

## Example: Searching `Dolo650`

1. **Input & Normalization:** User enters `Dolo650`. Regex strips `650` → `Dolo` → dictionary maps it to **`Paracetamol`**.
2. **Cache Check:** Checks Upstash Redis (`moleculeiq:report:paracetamol`). On cache miss, starts the 5-agent SSE stream.
3. **Parallel Data Fetch:**
   - **Clinical:** Fetches active/completed trials from ClinicalTrials.gov v2.
   - **Literature:** Fetches peer-reviewed papers and citation counts from Europe PMC.
   - **Market:** Checks FDA approvals and sponsors via openFDA Drugs@FDA.
   - **Patents:** Fetches patent numbers from PubChem Patents (marked `Expiry Unverified` if legal expiry is unconfirmed).
   - **Repurposing:** Queries Open Targets + ChEMBL for new disease candidates and attaches NCT/PMID evidence.
4. **Output:** Displays the 0–100 Opportunity Score, Confidence breakdown, Repurposing cards, Formulation suggestions, and downloadable **PDF / JSON** dossiers.

---

## Where the Data Comes From

MoleculeIQ does not use a static medical dataset — all research data is fetched live from public APIs:

| Domain | Source | Data Fetched | Provenance Rule |
|---|---|---|---|
| **Drug Normalization** | PubChem PUG-REST, openFDA, Gemini | Canonical generic name & synonyms | Local regex + dictionary first; Gemini only as last fallback |
| **Clinical Trials** | ClinicalTrials.gov API v2 | Trial IDs (`NCT`), phases, status, sponsors | `Verified` when records > 0; `No Data` otherwise |
| **Scientific Literature** | Europe PMC REST API | `PMID`/`DOI`, titles, journals, citation counts | `Verified` when papers > 0; `No Data` otherwise |
| **Market Intelligence** | openFDA Drugs@FDA | Approved sponsors, applications, drug classes | `Verified` from openFDA; baseline estimates tagged `Simulated` and excluded from score |
| **Patent Landscape** | PubChem Patents (WIPO / USPTO / EPO) | Patent IDs & jurisdictions | `Verified` IDs; labeled `Expiry Unverified` unless legal expiry is confirmed |
| **Drug Repurposing** | Open Targets GraphQL + ChEMBL REST | Targets, MoA, candidate indications (`EFO`/`MONDO`) | Existing approved indications filtered out; backed by NCT/PMID links |

> **Note on Database:** There is no complex relational schema — Supabase PostgreSQL is only used for a single `public.users` table (user authentication), with an in-memory fallback if the database is unreachable.

---

## System Architecture

```mermaid
flowchart TD
    User["User"] -->|"HTTP / SSE"| Auth{"JWT Auth"}
    Auth <--> DB[("Supabase")]
    Auth -->|"Invalid"| E401["401 Unauthorized"]
    Auth -->|"Valid"| Gate{"Drug Gate & Normalizer"}
    Gate -->|"Non-Drug"| E400["400 Rejected"]
    Gate -->|"Valid Molecule"| Cache{"Redis Cache"}
    Cache -->|"Hit"| Out["Response & Summarized Report"]
    Cache -->|"Miss"| Agents

    subgraph Agents["Parallel 5-Agent Research Workflow (SSE)"]
        direction TB
        A1["Clinical Agent"] <--> S1["ClinicalTrials.gov"]
        A2["Literature Agent"] <--> S2["Europe PMC"]
        A3["Market Agent"] <--> S3["openFDA"]
        A4["Patent Agent"] <--> S4["PubChem Patents"]
        A5["Repurposing Agent"] <--> S5["Open Targets & ChEMBL"]
    end

    Agents --> Agg["Aggregation & 0-100 Scoring"]
    Agg --> Sum["Gemini / Rule-Based Summary"]
    Sum -->|"SSE / PDF / JSON"| Out["Response & Summarized Report"]
```

---

## Data Flow

```mermaid
flowchart LR
    Q["Query (e.g., Dolo650)"] --> G{"Valid Drug?"}
    G -->|"No (Water / Air)"| R["Rejected (400 / Failed)"]
    G -->|"Yes"| N["4-Layer SynonymResolver"]
    N --> C{"Redis Cache Hit?"}
    C -->|"Yes"| S["Stream Cached Result"]
    C -->|"No"| P["5 Parallel Agents + Live SSE Events"]
    P --> E{"Evidence Found?"}
    E -->|"No (e.g., Hello World)"| NF["Show 'No Verified Evidence'"]
    E -->|"Yes"| SC["0-100 Scoring (Real Sources Only)"]
    SC --> EX["Executive Summary + PDF / JSON Export"]
```

---

## Tech Stack

| Layer | Technologies |
|---|---|
| **Backend** | Python, FastAPI, Uvicorn, LangGraph, Pydantic, httpx, ReportLab |
| **Frontend** | React 19, Vite 8, Tailwind CSS v4, React Router, Axios, Lucide Icons |
| **LLM** | Google Gemini REST API (`gemini-flash-lite-latest`) with rule-based fallback |
| **Auth** | Google OAuth 2.0 (`google-auth`, `@react-oauth/google`), Email/Password (`PBKDF2`), PyJWT (Access + Refresh), HttpOnly Cookies |
| **Cache & DB** | Upstash Redis (`24h` TTL + in-memory fallback), Supabase PostgreSQL (`public.users`) |

---

## Project Structure

```text
MoleculeIQ/
├── backend/
│   ├── scripts/create_users_table.sql   # Supabase users table schema
│   ├── tests/test_p0_integrity.py       # Scoring & patent provenance tests
│   └── src/app/
│       ├── main.py                      # FastAPI app, CORS, /health
│       ├── agents/                      # Clinical, Literature, Market, Patent, Repurposing
│       ├── api/                         # /research, /stream (SSE), /medical-suggestion
│       ├── auth/                        # JWT access/refresh, PBKDF2 hashing, dependencies
│       ├── core/config.py               # Environment settings
│       ├── domain/                      # Dataclass models & AgentState
│       ├── infrastructure/              # API clients, Redis cache, Supabase repositories
│       ├── orchestrator/                # LangGraph StateGraph
│       └── services/                    # Synonym, Aggregation, Scoring, Report, PDF, JSON
└── frontend/
    └── src/
        ├── auth/                        # AuthContext, AuthButton, ProtectedRoute
        ├── components/                  # Dashboard cards, Timeline, Report UI
        ├── hooks/useResearch.js         # SSE lifecycle & progress state
        ├── pages/                       # Landing, Research, Formulations, Report
        └── services/                    # apiClient (auto-refresh), researchService, pdfService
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

### 2. Backend Tests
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

### Environment Variables

**Backend (`backend/.env`):**
```env
APP_ENV=development
CORS_ORIGINS=http://localhost:5173
GOOGLE_CLIENT_ID=your-google-client-id.apps.googleusercontent.com
JWT_SECRET_KEY=your-secret-key
JWT_ACCESS_EXPIRE_MINUTES=30
JWT_REFRESH_EXPIRE_DAYS=7
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_KEY=your-supabase-anon-key
REDIS_URL=rediss://default:token@instance.upstash.io:6379
GEMINI_API_KEY=your-gemini-api-key
```

**Frontend (`frontend/.env`):**
```env
VITE_API_BASE_URL=http://127.0.0.1:8000
VITE_GOOGLE_CLIENT_ID=your-google-client-id.apps.googleusercontent.com
```

---

## API Overview

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| `GET` | `/health` | Public | Health check |
| `POST` | `/api/auth/google` | Public | Verify Google ID token & issue access + refresh JWTs |
| `POST` | `/api/auth/register` | Public | Create user account |
| `POST` | `/api/auth/login` | Public | Sign in & issue access + refresh JWTs |
| `POST` | `/api/auth/refresh` | Refresh JWT | Rotate refresh token & issue new access JWT |
| `GET` | `/api/auth/me` | JWT | Get current user profile |
| `POST` | `/api/auth/logout` | Public | Clear `access_token` & `refresh_token` cookies |
| `GET` | `/api/v1/research/stream` | JWT | Run 5-agent pipeline & stream SSE events |
| `POST` | `/api/research` | JWT | Run LangGraph pipeline (REST JSON) |
| `GET` | `/api/v1/medical-suggestion/` | JWT | Get formulation & salt suggestions |
| `GET` | `/api/research/pdf` | JWT | Download ReportLab PDF dossier |
| `POST` | `/api/research/json` | JWT | Download JSON research export |
