# UPI FraudWatch

**Tagline:** *A Conditional Probability Approach to Identifying Fraudulent UPI Transactions Based on Transaction Time, Amount and Location Patterns*

UPI FraudWatch is a real-time, interpretable fraud scoring web application built with **FastAPI**, **SQLAlchemy 2**, **WebSockets**, **React 18 + TypeScript**, **Tailwind CSS**, and **Recharts**. Every transaction is scored in `< 50 ms` (typically `< 1 ms` CPU) using **only conditional probability and Bayes' Theorem** — zero black-box ML classifiers.

> **Honest Data & Privacy Notice:** There is no public live UPI feed. UPI FraudWatch is built to ingest real transactions from any authorized bank or PSP webhook, message queue (Kafka), or file export using **HMAC-hashed `user_ref` tokens** and strict access controls (never storing raw names, phone numbers, or VPAs). For development and demonstration, it ships with a synthetic 100,000-row seed dataset and an in-app transaction simulator clearly labelled **"Simulated data"** whenever active.

---

## 1. System Architecture

```text
  [PSP Webhook / REST POST /api/v1/transactions/ingest]  ──┐
  [CSV Bulk Upload /api/v1/transactions/upload-csv]       ──┼──▶ [IngestService]
  [Asyncio Simulator (1–100 tps, source=simulator)]       ──┘        │
                                                                     ▼
  1. Validate & Deduplicate (external_txn_id)
  2. HMAC-hash user_ref & lookup UserState (last lat/lon/timestamp)
  3. Extract Features (Time hour 0–23, Amount bin ₹k, Travel Speed km/h)
  4. Hand-Written BayesFraudModel (log-space P(F | T, A, L) + LLR breakdown)
  5. Risk Score (0–100) + Class (Normal / Suspicious / Potentially Fraudulent)
  6. Persist Transaction + Alert + UserState -> Broadcast over WS /ws/live
                                                                     │
                                                                     ▼
  [React 18 Live Dashboard] ◀── WebSocket /ws/live (JWT + auto-reconnect)
        │
        └── Analyst clicks "Confirm Fraud" or "False Alarm"
              └── PATCH /api/v1/alerts/{id} -> Online model_counts update!
```

---

## 2. Mathematical Formulas

Let $F$ = Fraud (`label=1`), $N$ = Normal (`label=0`), and $T, A, L$ = discrete Time, Amount, and Travel-Speed features.

- **Basic Probability / Priors:** $P(F) = \frac{n(F)}{n(S)}, \quad P(N) = 1 - P(F)$
- **Conditional Probability:** $P(A \mid B) = \frac{P(A \cap B)}{P(B)}, \; P(B) > 0$
- **Joint Probability:** $P(A \cap B) = P(B \mid A) \cdot P(A)$
- **Law of Total Probability:** $P(B) = P(B \mid F)P(F) + P(B \mid N)P(N)$
- **Single-Feature Bayes:** $P(F \mid B) = \frac{P(B \mid F)P(F)}{P(B)}$
- **Laplace Smoothing ($\alpha = 1$):** $P(X=b \mid C) = \frac{\text{count}(X=b, C) + \alpha}{\text{count}(C) + \alpha \cdot K}$
- **Combined Posterior (Naive Bayes conditional independence, log space):**
  $$P(F \mid T, A, L) = \frac{P(T \mid F)P(A \mid F)P(L \mid F)P(F)}{P(T \mid F)P(A \mid F)P(L \mid F)P(F) + P(T \mid N)P(A \mid N)P(L \mid N)P(N)}$$

---

## 3. Quick Start

### Option A: Docker Compose (PostgreSQL + FastAPI + React/Nginx)
```bash
cp .env.example .env
docker-compose up --build
# Seed 100k synthetic training counts (optional; auto-seeds on first boot if empty)
make seed
```
Open `http://localhost:3000` (API docs at `http://localhost:8000/docs`).

### Option B: Local Development (SQLite fallback)
```bash
# 1. Backend
cd backend
python -m venv .venv
.venv\Scripts\activate      # or source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000

# 2. Frontend (new terminal)
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`. Default demo accounts:
- **Admin:** `admin@fraudwatch.local` / `AdminPass123!`
- **Analyst:** `analyst@fraudwatch.local` / `AnalystPass123!`
- **Viewer:** `viewer@fraudwatch.local` / `ViewerPass123!`

### Option C: Deploy Backend on Render & Frontend on Vercel

1. **Push `upi-fraudwatch/` to GitHub.**
2. **Deploy Backend + PostgreSQL on Render:**
   - In Render Dashboard, click **New → Blueprint** and select your GitHub repo (`render.yaml` is at the repo root).
   - Render automatically creates `upi-fraudwatch-db` (PostgreSQL) and `upi-fraudwatch-api` (`uvicorn app.main:app --host 0.0.0.0 --port $PORT`).
   - When prompted for `DEFAULT_ADMIN_PASSWORD`, enter a strong admin password.
   - Note your live backend URL, e.g. `https://upi-fraudwatch-api.onrender.com` (check `/health` and `/docs`).
3. **Deploy Frontend on Vercel:**
   - In Vercel Dashboard, click **Add New → Project** and import the same GitHub repo.
   - Set **Root Directory** to `frontend` (Framework Preset: **Vite**).
   - Add Environment Variable:
     - `VITE_API_URL` = `https://upi-fraudwatch-api.onrender.com` (no trailing slash).
   - Deploy. `frontend/vercel.json` handles React Router SPA rewrites automatically.
4. **Tighten CORS (optional):**
   - `render.yaml` enables `CORS_ORIGIN_REGEX=https://.*\.vercel\.app` so Vercel preview and production URLs work immediately. In production, set `CORS_ORIGINS` to your exact `https://<your-app>.vercel.app` domain and clear `CORS_ORIGIN_REGEX`.

---

## 4. API Ingestion Example (`curl`)

```bash
curl -X POST http://localhost:8000/api/v1/transactions/ingest \
  -H "Content-Type: application/json" \
  -H "X-API-Key: dev-ingest-api-key-change-me" \
  -d '{
    "transaction_id": "UPI-2025-99001",
    "user_ref": "payer_vpa_token_42",
    "timestamp": "2025-05-01T02:15:00Z",
    "amount": 25000.0,
    "lat": 28.6139,
    "lon": 77.2090,
    "region": "Delhi",
    "speed_kmph": 1250.0
  }'
```

### Connecting a Real Authorized Source
See `backend/app/services/adapters.py` (`BankWebhookAdapter` and `KafkaConsumerAdapterStub`). Before connecting any production bank/PSP feed:
1. Obtain formal authorization and comply with RBI/NPCI data-governance mandates.
2. Replace default `JWT_SECRET`, `INGEST_API_KEY`, and `USER_HMAC_SECRET` via environment variables.
3. Ensure customer identifiers are de-identified via HMAC before storage.

---

## 5. Running Tests & Offline Benchmark

```bash
# Backend unit + API + WebSocket + simulator tests
cd backend && pytest -v

# 70/30 stratified offline benchmark on 100k synthetic rows
cd backend && python -m app.seed.generate_training_data --benchmark

# Frontend Vitest + TypeScript check
cd frontend && npm run lint && npm test
```

---

## 6. Limitations & Future Scope

**Limitations:**
- **Naive Independence Assumption:** Factorizes $P(T,A,L \mid C)$ independently across features.
- **Severe Class Imbalance (~1.05% Fraud):** Raw accuracy (~98–99%) is misleading; use Precision, Recall, F1, and PR-AUC.
- **Discretization:** Fixed INR and speed bins trade fine boundary resolution for interpretability and `< 1 ms` scoring.
- **Synthetic Seed Data:** Initial priors/likelihoods come from synthetic distributions until replaced by verified production labels.
- **Cost-Sensitive Thresholds:** Operational cutoffs depend on business cost of false alarms vs. missed fraud.

**Future Scope:**
- Machine-learning classification (calibrated GBDT / logistic baselines with SHAP)
- Richer behavioural features (device fingerprint, new payee VPA, transaction velocity bursts)
- Geographic anomaly detection (user mobility graphs, IP/SIM consistency)
- Adaptive probability thresholds per user segment or time window
- Core banking / PSP switch integration for automated step-up OTP challenges
