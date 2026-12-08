# Smart Order Processing & AI Classification System

AI Web App assignment — the project is split into **3 independent parts**: `ml/` (data pipeline
+ training), `api/` (FastAPI), `web/` (plain HTML/CSS/JS). The `online_retail.csv` dataset is
imported into **local PostgreSQL**, the ML model classifies invoice value into
**High / Medium / Low**, the API serves predictions + queries, and the web shows a dashboard
and a prediction form.

## Project structure

```
ASM/
├── ml/                        # ML — 5 modules, run in order
│   ├── common.py              # Shared paths + DB connection
│   ├── import_data.py         # 1. Import CSV → raw_orders table (Postgres, COPY)
│   ├── clean_data.py          # 2. Handle nulls, filter, label target → invoices table
│   ├── train_model.py         # 3. Train pipeline → model.pkl
│   ├── test_model.py          # 4. Evaluate model (accuracy + confusion matrix)
│   ├── evaluate.py            # 5. EDA + ROC/PR/metrics → evaluation.json
│   ├── evaluation.json        # Chart data served by GET /api/evaluation
│   └── model.pkl              # Trained model (the only artifact)
├── api/                       # API (FastAPI, port 8000)
│   ├── main.py                # Entrypoint: CORS + mount the routers
│   ├── config.py              # Project root, DATABASE_URL, MODEL_PATH
│   ├── database.py            # SQLAlchemy engine/session + get_db
│   ├── models.py              # ORM tables (Invoice, Prediction, User, OtpCode, UserSession)
│   ├── schemas.py             # Pydantic request/response models
│   ├── auth_utils.py          # bcrypt hashing, session tokens, OTP helpers
│   ├── email_utils.py         # Gmail SMTP sender (SMTP_* env vars)
│   ├── seed_admin.py          # First admin account: python -m api.seed_admin
│   ├── ml_model.py            # Loads model.pkl + FEATURES order
│   └── routers/               # Route modules
│       ├── predict.py         # POST /api/predict, GET /api/predictions (loads model.pkl)
│       ├── invoices.py        # GET /api/invoices, /api/invoices/{id}
│       ├── stats.py           # GET /api/stats (incl. label_thresholds note)
│       ├── evaluation.py      # GET /api/evaluation (analysis charts data)
│       ├── auth.py            # login / logout / me + 3-step OTP password reset
│       └── health.py          # GET /api/health
├── web/                       # WEB (plain HTML/CSS/JS, no build step)
│   ├── index.html             # Dashboard: stat cards, charts, invoice table
│   ├── predict.html           # Order form → prediction + history
│   ├── analysis.html          # Dataset EDA + model evaluation charts
│   ├── login.html             # Sign in + 3-step forgot-password (Gmail OTP)
│   ├── css/style.css
│   └── js/{app.js, predict.js, analysis.js, auth.js, auth-nav.js}
├── data/data-raw/online_retail.csv   # Raw dataset (541,909 rows, not committed to Git)
├── requirements.txt
├── .env.example
└── README.md
```

## The ML problem

**Invoice value classification** — predict `High / Medium / Low` from invoice features:

- **Data**: `online_retail.csv` (UCI Online Retail, 541,909 transaction rows).
- **Cleaning** (`clean_data.py`): drop cancelled invoices (`InvoiceNo` starting with `C`),
  rows with `Quantity <= 0`, `UnitPrice <= 0` or a NULL description; NULL `CustomerID`
  → `'unknown'` (keep the invoice instead of losing 25% of the data).
- **Target = `priority`**: cut from the invoice's `total_amount` at the data percentiles
  (stored in the `label_thresholds` table):
  `Low ≤ 303.84 < Medium ≤ 940.89 < High` → 9,980 / 7,984 / 1,996 invoices.
  This threshold is shown as a small note on both web pages (fetched from `/api/stats`).
- **Features**: `n_lines, total_qty, avg_price, max_price, n_unique_items, day_of_week, country`
  — `total_amount` is **not** used as a feature (it would leak the label).
- **Model**: `ColumnTransformer(StandardScaler + OneHotEncoder) → RandomForestClassifier`
  (`class_weight="balanced"`, stratified 80/20 split).
- **Result**: Accuracy **86.6%** — F1: High 0.857 · Medium 0.837 · Low 0.893
  (recall High 89.5%).

## API

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/predict` | Order lines + country → predicted High/Medium/Low + probabilities (saved to `predictions`) |
| `POST` | `/api/predict/upload` | Raw transaction CSV (max 3 MiB) → predictions grouped by invoice; results are downloadable and not saved to history |
| `GET` | `/api/predictions?limit=` | Recent prediction history |
| `GET` | `/api/invoices?page&limit&priority&country` | Invoice list (paginated, filterable) |
| `GET` | `/api/invoices/{invoice_no}` | Invoice detail with its raw line items |
| `GET` | `/api/stats` | Totals, target label distribution, top countries, monthly revenue, `label_thresholds` (target note) |
| `GET` | `/api/evaluation` | Dataset EDA + evaluation charts data (from `ml/evaluation.json`) |
| `POST` | `/api/auth/login` | Email + password → session token (Bearer) |
| `GET` | `/api/auth/me` | Current user (validates the Bearer token) |
| `POST` | `/api/auth/logout` | Delete the current session |
| `POST` | `/api/auth/forgot-password` | Step 1: email a 6-digit OTP (1/min, generic response) |
| `POST` | `/api/auth/verify-otp` | Step 2: check the code → single-use reset token |
| `POST` | `/api/auth/reset-password` | Step 3: set the new password, revoke all sessions |
| `GET` | `/api/health` | Health check (model_loaded, database) |

### Batch prediction from CSV

On `predict.html`, select a UTF-8 CSV of raw transactions and choose **Upload and
predict**. Required column names (case-insensitive): `InvoiceNo`, `StockCode`,
`Description`, `Quantity`, `InvoiceDate`, `UnitPrice`, and `Country`. Each invoice may
span multiple rows; the API aggregates its features and returns one prediction per
invoice. Cancelled invoices and invalid transaction rows are skipped.

Uploads are limited to **3 MiB** and **2,000 invoices** per request to fit serverless
request/runtime limits. Results appear in the page and can be downloaded as a CSV; batch
predictions are not saved to the database history.

Example:

```bash
curl -X POST http://127.0.0.1:8000/api/predict \
  -H "Content-Type: application/json" \
  -d '{"country":"United Kingdom","items":[{"description":"WHITE HANGING HEART","quantity":2400,"unit_price":4.95}]}'
# -> {"id":3,"priority":"High","confidence":0.88,"probabilities":{...},"total_amount":11880.0,...}
```

## Running locally (order matters)

```bash
# 0. Environment (Python 3.11+, Postgres running)
source .venv/bin/activate
pip install -r requirements.txt
# Set DATABASE_URL (and SMTP_* if needed) in .env, then export its values:
cp .env.example .env
set -a && source .env && set +a
# Local alternative: postgresql+psycopg2://postgres:123456@localhost:5432/ASM (env override)

# 1. ML — 5 steps in order
python ml/import_data.py     # CSV → raw_orders (COPY ~541k rows)
python ml/clean_data.py      # Handle nulls + label target → invoices
python ml/train_model.py     # Train → ml/model.pkl
python ml/test_model.py      # Evaluate: accuracy + confusion matrix
python ml/evaluate.py        # EDA + ROC/PR/metrics → ml/evaluation.json

# 2. API (port 8000)
uvicorn api.main:app --reload
python -m api.seed_admin     # create/reset admin; enter password securely in terminal

# 3. WEB (port 5501) — in another terminal
python -m http.server 5501 --directory web
```

Open **http://127.0.0.1:5501** (dashboard) · **http://127.0.0.1:8000/docs** (Swagger).
> Port 5500 is often taken by VS Code's Live Preview — the API allows CORS for 5500 **and** 5501.

## Deploying on Vercel

Import the Git repository into Vercel and keep the project root set to the repository
root. Before deploying, add these environment variables in **Project Settings →
Environment Variables**:

- `DATABASE_URL`: a PostgreSQL connection string. Use the provider's pooled URL where
  available, and URL-encode special characters in the password.
- `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`: optional; required only for
  sending password-reset emails.

`vercel.json` routes requests to the FastAPI function. The app serves the pages in `web/`
and the `/api/*` endpoints from the same domain. The trained model (`ml/model.pkl`) and
evaluation data are included in the function bundle. The target database must already
contain the invoice data and `label_thresholds` table; the API creates its prediction and
authentication tables. Run `python -m api.seed_admin` against that same database to
create or reset the admin account; the script prompts for a password without displaying it.

If a deployment still returns `500 FUNCTION_INVOCATION_FAILED`, open the failed
deployment's **Functions → Logs** in Vercel and check that `DATABASE_URL` is set and
reachable. Do not commit `.env` or paste database/SMTP credentials into source files.

## Dataset & model analysis (`analysis.html`)

`python ml/evaluate.py` (step 5) writes `ml/evaluation.json`, served by `GET /api/evaluation`
and rendered with Chart.js on the **Analysis** page:

- **Dataset**: class distribution + imbalance check (majority:minority ratio, flagged when
  ≥ 2:1), missing-value statistics per raw column, key feature summaries
  (min / Q1 / median / mean / Q3 / max).
- **Evaluation** (identical split to training, `random_state=42`): accuracy, per-class
  Precision / Recall / F1, ROC-AUC (one-vs-rest + macro), a confusion-matrix heat table,
  the ROC curve with the ★ optimal threshold (Youden's J) and the Precision-Recall curve
  with average precision (AP).

Rerun `python ml/evaluate.py` after retraining to refresh the page.

## Authentication (login + Gmail OTP password reset)

- **Tables** (created at API startup): `users` (bcrypt password hash, role `admin|user`),
  `otp_codes` (SHA-256 of the 6-digit code, 10-minute expiry, max 5 attempts, single use)
  and `user_sessions` (SHA-256 of the bearer token, 7-day lifetime).
- **Admin account**: `python -m api.seed_admin` → creates or resets `admin@local.dev`;
  enter and confirm the password securely in the terminal. Existing sessions are revoked.
- **Login**: `POST /api/auth/login` (bcrypt, constant-time even for unknown emails) →
  token in `localStorage`; every page restores the state via `GET /api/auth/me` and shows
  the account in the nav (`auth-nav.js`).
- **Forgot password — 3 steps** (`login.html`):
  1. `POST /api/auth/forgot-password` → emails a fresh 6-digit code (throttled to 1/min,
     always the same generic response → accounts cannot be enumerated);
  2. `POST /api/auth/verify-otp` → checks expiry + attempt cap → consumes the code and
     issues a single-use reset token (10 minutes);
  3. `POST /api/auth/reset-password` → stores the new bcrypt hash, burns the token and
     revokes every session of that user.
- **Gmail SMTP**: set `SMTP_HOST / SMTP_PORT / SMTP_USER / SMTP_PASSWORD` (Gmail
  *App Password*) — see `.env.example`. Without SMTP configured the code is printed to the
  API log (`DEV ONLY` line) so the whole flow can be tested locally.

## Technical notes

- **Separation of concerns**: `ml/` only depends on `common.py` (never imports `api/`);
  `api/` loads `ml/model.pkl` by absolute path; `web/` only talks HTTP — the three parts
  can change independently.
- `api/main.py` only assembles the app; each concern lives in its own file:
  `database.py` (connection) → `models.py` (tables) → `schemas.py` (JSON) →
  `routers/` (endpoints). `routers/predict.py` is the only file that loads the model.
- The web runs on port 5501 and the API on 8000 → the API enables CORS for `localhost:5501`
  (and 5500) so the browser may call the API cross-origin.
- All UI text, column names and messages are in English; the target (`priority`) is explained
  in a small note (`target-note`) on both web pages — thresholds are fetched live from
  `/api/stats` → `label_thresholds`, so retraining with new thresholds updates the note
  automatically.
- The `invoices` + `label_thresholds` tables are created by `clean_data.py`; the
  `predictions`, `users`, `otp_codes` and `user_sessions` tables are created at API startup
  (`create_all`).
- `test_model.py` rebuilds the exact same train/test split as `train_model.py`
  (same data + `random_state=42`), so no extra test file needs to be saved.
- To run from scratch: just rerun `import_data.py` → `clean_data.py` → `train_model.py`.
