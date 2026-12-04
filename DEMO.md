# PACD-RAG 2-Minute Guided Demo (`SYNTHETIC_DEMO_ONLY`)

> **Transparency Notice:** Demo profiles, fairness cohorts, and seeded mastery records are explicitly labeled `SYNTHETIC_DEMO_ONLY` / heuristic adapters and do **not** claim empirical accuracy on live REVA University student cohorts.

---

## 0. One-Command Launch (30 sec)

Set a strong JWT secret (startup fails closed without one), seed demo state cleanly, and boot the app:

```powershell
# PowerShell (local single-worker server on :8002)
$env:JWT_SECRET_KEY = "demo-secret-key-at-least-32-characters-long"
$env:PACD_EXPOSE_DEV_OTP = "false"

python scripts/seed_synthetic_demo.py
python app.py
```

Or run the containerized stack (Python 3.12 + Pinned ChromaDB 1.5.9):

```powershell
$env:JWT_SECRET_KEY = "demo-secret-key-at-least-32-characters-long"
docker compose up --build -d
python scripts/seed_synthetic_demo.py
```

Open **`http://localhost:8002/`**.

---

## 1. Security & Portal Walkthrough (0:30 – 1:15)

1. **Gateway (`/`):** Notice the deduplicated login gateway with the explicit **Synthetic Research Demo & DPDP Act 2023 Notice**. Protected `/uploads/*` URLs return `401` unauthenticated (`test_rbac_idor_routes.py`).
2. **Student Portal (`/student`):**
   - Check **Academic Standing**: displays calibrated risk tier, confidence/abstention band (**F5**), and plain-language SHAP drivers (**F6**).
   - Scroll to **Concept Mastery DAG Heatmap (F1)**: interactive SVG graph highlights mastered nodes (green), borderline (amber), weak ancestors (red), and prerequisite paths to target concepts.
   - Start **Prerequisite-Aware BKT Adaptive Quiz (F2)**: selects the earliest unmastered (`< tau_mastery = 0.60`) ancestor concept and persists updates in SQLite WAL.
   - Click **Export 5-Day Remedial Plan (`.ics`) (F8)** and inspect the **DPDP Privacy Consent** toggle (**P0-10**).

---

## 2. Faculty Console Walkthrough (1:15 – 2:00)

1. Open **`/faculty`** (authenticated with faculty role).
2. View **Class-Level Concept Mastery Heatmap (F1)** across the cohort DAG.
3. Inspect **Intervention Outcome Loop (F3)**: see seeded `[SYNTHETIC_DEMO_ONLY]` baseline risk vs `IMPROVED` delta (`68.0% -> 34.0%`), and click **Re-score** on the pending check-in.
4. Check **AI Ops Telemetry Dashboard (F7)** (`/api/logs/ops-metrics`) showing request latency (avg/p95), Bedrock -> Flux -> Local fallback rate, faithfulness guard reject rate, and estimated cost per call.

---

## 3. Automated Verification Commands

```powershell
python -m ruff check student_success_platform/src app.py
cd student_success_platform
python -m pytest tests/ -v --tb=short
```
