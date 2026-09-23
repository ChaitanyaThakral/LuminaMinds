# Lumina Mind

A wellness chat app with AI risk classification, plus the **data stack that measures how people use it**:
an event pipeline, a tested dbt warehouse, a power-analyzed A/B test and a dashboard.

[![Data pipeline](https://github.com/ChaitanyaThakral/LuminaMinds/actions/workflows/pipeline.yml/badge.svg)](https://github.com/ChaitanyaThakral/LuminaMinds/actions/workflows/pipeline.yml)

**[Live dashboard](#)** (link coming soon) · **[Insights memo](analysis/INSIGHTS.md)** · **[A/B test](analysis/ab_test_results.md)** · **[SQL answers](analysis/query_results.md)**

> **All usage data is simulated.** No real users or conversations are involved. The simulator sets how people
> behave (for example, the chance of returning each week). Retention, drop-off and the A/B result are then
> measured by the pipeline, not typed in. They show that the method works, not how real users behave.

## Results

Written by `make results` from a real run (3,200 users, seed 42).

<!-- results:start -->
| Measure | Result |
|---|---|
| Events | 56,717 delivered, 56,449 after removing duplicates |
| Users | 3,200 |
| Sessions | 7,464 |
| dbt models / data tests | 14 / 53 |
| No return within 14 days of first session | 52.1% of 2,695 users |
| No return by the end of the data | 36.9% of the same users |
| 14-day return rate, 5+ vs 1-4 first-session messages | 67.1% vs 37.9% (1.77x) |
| A/B test users | 3,200 (1,571 in A, 1,629 in B; 1,520 needed in each) |
| A/B lift in onboarding completion | +3.3 points (+5.5% relative) |
| A/B 95% confidence interval | -0.1 to +6.6 points |
| A/B p-value | 0.060 (not significant at 0.05) |
| Highest-risk segment | Night-time users, 0.52 high-risk sessions per user |
| Rows processed by the event model, full run | 56,449 |
| Rows processed by the event model, one new day | 1,671 (97% fewer) |
<!-- results:end -->

The simulator gives variant B a true effect of +5 points, and this test did not detect it. That is expected about
1 time in 5 at 80% power, and it is reported as measured.

## Architecture

```mermaid
graph LR
    A[Python simulator] -->|CSV| B[(Postgres: raw)]
    B --> C[dbt staging<br/>types, duplicates]
    C --> D[dbt intermediate<br/>first sessions, onboarding]
    D --> E[(dbt marts)]
    E --> F[SQL analysis and A/B test]
    E -->|Parquet| G[Streamlit dashboard]
    F --> G
    H[GitHub Actions] -.->|runs everything on each push| A
    H -.->|a data check fails| I[GitHub issue]
```

## Run the pipeline in 3 commands

You need Docker, `make` and Python 3.12 or newer.

```bash
git clone https://github.com/ChaitanyaThakral/LuminaMinds.git && cd LuminaMinds
make install
make pipeline
```

| Then try | What it does |
|---|---|
| `make dashboard` | Opens the analytics dashboard |
| `make analysis` | Runs the A/B test and SQL questions |
| `make append-day` | Adds one new day and processes only recent rows |
| `make test` | Runs the Python tests |
| `make results` | Measures the table above again |

## Data model

| Layer | Models | Purpose |
|---|---|---|
| `raw` | `users`, `sessions`, `events` | Untouched copies of the files, all text, with `_loaded_at` |
| `staging` | `stg_users`, `stg_sessions`, `stg_events` (incremental) | Correct types, one row per id |
| `intermediate` | `int_session_activity`, `int_user_first_session`, `int_onboarding_progress`, `int_observation_window` | Shared logic |
| `analytics` | `dim_users` | One row per user |
| | `fct_sessions` (incremental) | One row per session, compared with the previous one |
| | `fct_daily_engagement`, `fct_weekly_engagement` | Active users, sessions and messages by segment |
| | `mart_onboarding_funnel` | Conversion at each step, by variant and segment |
| | `mart_retention_cohorts` | Signup week by weeks since signup |
| | `mart_ab_test` | Users and conversions per variant |

- **Incremental runs** reprocess the last day of data as well as the new rows, because a session that runs past
  midnight arrives a day late. Row counts per run are kept in `analytics.pipeline_run_log`. The other tables are
  small and are rebuilt each time.
- **Data checks:** if a dbt test or freshness check fails in CI, the run fails and opens a GitHub issue that lists it.

| Folder | Contents |
|---|---|
| `pipeline/` | Simulator, loader, Parquet export and tests |
| `dbt/` | Models, data tests and analysis SQL |
| `analysis/` | A/B test, results and memo |
| `dashboard/analytics_app.py` | Analytics dashboard |

---

# The app

Text and voice chat for reflection. It uses AI-powered mental health classification and generates personalized feedback reports.

## Features

- **Authentication** — Sign up and log in. Feedback reports are unique per user.
- **Text Chat** — Converse with an empathetic OpenAI assistant at your own pace.
- **Voice Chat** — Live voice conversations via VAPI. HIPAA-compliant; calls are never recorded.
- **AI Feedback Reports** — Finish a session after 5+ messages to get a summarized report and classification from our feedback assistant.
- **ML Classification** — Two-stage pipeline: mood (Anxiety, Depression, Normal, Stress) and risk (Suicidal).
- **Privacy Policy** — Clear explanation of how we protect user data.
- **Get Help** — Crisis resources (911, 988) and medical disclaimer.

## App tech stack

| Layer | Tech |
|-------|------|
| Frontend | React, TypeScript, Vite, React Router, Tailwind CSS |
| Backend | Node.js, Express |
| Auth | JWT, bcrypt |
| ML | Python, FastAPI, PyTorch, DeBERTa (mood + risk models) |
| Analytics | Pandas, scikit-learn, DuckDB, Streamlit, SHAP, Pytest |
| APIs | OpenAI Assistants, VAPI |

## App setup

### 1. Install dependencies

```bash
npm install
cd backend && npm install
cd frontend && npm install
cd ../ml && pip install -r requirements.txt
```

### 2. Environment variables

**Never commit `.env` files.** Copy the example files and add your keys:

```bash
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env
```

**Backend** (`backend/.env`):

| Variable | Description |
|----------|-------------|
| `PORT` | Server port (default: 3001) |
| `OPENAI_API_KEY` | OpenAI API key |
| `OPENAI_ASSISTANT_ID` | Chat assistant ID |
| `FEEDBACK_ASSISTANT_ID` | Feedback/summary assistant ID |
| `VAPI_PUBLIC_KEY` | VAPI public key |
| `VAPI_ASSISTANT_ID` | VAPI voice assistant ID |
| `ML_SERVICE_URL` | ML service URL (default: http://localhost:8000) |
| `JWT_SECRET` | **Required.** Secret for JWT signing (use a strong random string) |

**Frontend** (`frontend/.env`):

| Variable | Description |
|----------|-------------|
| `VITE_VAPI_PUBLIC_KEY` | Same as backend VAPI_PUBLIC_KEY |
| `VITE_VAPI_ASSISTANT_ID` | Same as backend VAPI_ASSISTANT_ID |

### 3. Run

```bash
npm run dev
```

Starts all three services: ML (port 8000), backend (3001), frontend (5173).

## ML Models & Data Pipeline

Two-stage classification pipeline:

1. **Mood model** (`models/mood4_model`) — 4 labels: Anxiety/Stress, Bipolar/Disorder, Depression/Suicidal, Normal
2. **Risk model** (`models/risk_model`) — 2 labels: NotSuicidal, Suicidal

Combined output: primary label (Suicidal if risk ≥ 0.5, else top mood) plus scores for all categories.
Models achieved **0.95 ROC-AUC** on acute risk detection and **0.85 Macro-F1** on the 4-class mood classification.

**Note:** Model files (~1.4GB) are excluded from the repo (GitHub 100MB limit). Place your trained models in `models/mood4_model/` and `models/risk_model/` to run the ML service.

### Data Pipeline

```mermaid
graph TD
    A[(Raw Kaggle CSVs)] --> B[Cleaning & Normalization]
    B --> C[Tokenization DEBERTa]
    C --> D{Train/Test Split}
    D -->|80%| E[Model Training]
    D -->|20%| F[Model Evaluation]
    E --> G[Saved Weights]
    G --> H[FastAPI ML Service]
    I[User Chat Input] --> H
    H --> J[Risk & Mood Classification]
```
*See [DATA.md](DATA.md) for full pipeline details.*

## Analytics & Evaluation

We have built a comprehensive analytics suite for LuminaMind, covering everything from EDA to explainability.

- **[Data Pipeline Docs](DATA.md)**: Full details on preprocessing, tokenization, and splits for the 285K posts corpus.
- **[Streamlit Dashboard](dashboard/streamlit_app.py)**: Interactive UI for dataset stats, model performance, and SHAP token highlights. Run with `streamlit run dashboard/streamlit_app.py`.
- **[EDA Notebooks](notebooks/)**: In-depth psycholinguistic analysis of the Mental Health Corpus and Suicide Watch datasets.
- **[Model Evaluation](notebooks/outputs/evaluation/)**: Precision-recall curves (surfacing 12% PR tradeoff at clinical threshold), calibration curves, and confusion matrices.
- **[SHAP Explainability](notebooks/outputs/shap/shap_attributions.html)**: Interactive HTML showing token-level attributions for stakeholder-ready insights.
- **[SQL Analytics](analytics/query_results.md)**: DuckDB-powered session event analysis.
- **[A/B Comparison](experiments/mcnemar_results.md)**: DeBERTa vs. TF-IDF Logistic Regression experiment report (McNemar's test p<0.001).
- **[Test Suite](tests/)**: Pytest suite covering all analytics code.

## App structure

```
LuminaHealth/
├── backend/           # Express API
│   └── src/
│       ├── lib/       # auth, transcriptProcessor, userStore, feedbackReportStore
│       └── routes/    # auth, chat, transcripts, conversations, feedback
├── frontend/          # React + Vite
│   └── src/
│       ├── contexts/  # AuthContext
│       ├── pages/     # Home, Login, Signup, TextChat, VoiceChat, Reports, Feedback, Privacy, GetHelp
│       └── components/
├── ml/                # Python FastAPI ML service
│   └── main.py       # Two-stage predict endpoint
├── models/
│   ├── mood4_model/  # DeBERTa mood classifier
│   └── risk_model/   # DeBERTa risk classifier
└── README.md
```

## API Overview

| Endpoint | Auth | Description |
|----------|------|-------------|
| `POST /api/auth/signup` | No | Create account |
| `POST /api/auth/login` | No | Log in, get JWT |
| `POST /api/chat/message` | No | Text chat message |
| `POST /api/transcripts` | No | Voice transcript (stores per session) |
| `GET /api/conversations/:id/overall` | No | Overall ML analysis for conversation |
| `POST /api/feedback/finish-session` | Yes | Generate feedback report from transcript + ML output |
| `GET /api/feedback/reports` | Yes | List user's feedback reports |
| `GET /api/feedback/reports/:id` | Yes | Get single report |

## Data Storage

- **Users**: `backend/data/users.json` (hashed passwords)
- **Feedback reports**: `backend/data/feedback-reports.json` (no transcripts stored)
- **Transcripts**: In-memory only during session; never persisted in reports
- **Auth**: Session-only (sessionStorage). Clears when browser tab closes.