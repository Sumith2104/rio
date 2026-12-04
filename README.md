# PACD-RAG — AI Smart Campus & Prerequisite-Aware Academic Success Platform

An end-to-end **FastAPI + Machine Learning + Prerequisite-Graph Hybrid RAG** platform combining student early-warning analytics, Explainable AI (SHAP + DiCE-inspired recourse), interactive BKT prerequisite-DAG remediation (`68` concepts, `112` edges), and role-separated Student & Faculty portals.

> **Audit Status & Remediated Release:** See [CHANGELOG.md](file:///c:/Users/sumit/Downloads/rio/CHANGELOG.md) for the itemized verification and resolution of all 20 P0/P1 findings plus Features `F1–F8`, `F10`, and [DEMO.md](file:///c:/Users/sumit/Downloads/rio/DEMO.md) for the 2-minute synthetic walkthrough. For deep dive documentation, see [student_success_platform/README.md](file:///c:/Users/sumit/Downloads/rio/student_success_platform/README.md).

---

## 1. Quick Start (Single-Command / Local Dev)

```powershell
# 1. Configure environment secrets (JWT_SECRET_KEY >= 16 chars is mandatory; startup fails closed otherwise)
$env:JWT_SECRET_KEY = "replace-with-strong-random-32-char-secret"
$env:PACD_EXPOSE_DEV_OTP = "false"

# 2. Seed labeled synthetic demo state (`SYNTHETIC_DEMO_ONLY`) & launch server on :8002
python scripts/seed_synthetic_demo.py
python app.py
```

- **2-Minute Walkthrough:** See [DEMO.md](file:///c:/Users/sumit/Downloads/rio/DEMO.md)
- **Unified Login Gateway:** `http://localhost:8002/` (`/student` and `/faculty` dashboards use Bearer JWT + auto-refresh)
- **OpenAPI / Swagger UI:** `http://localhost:8002/docs`
- **Container Stack (Python 3.12 Slim + Pinned ChromaDB 1.5.9):**

```powershell
docker compose up --build
```

---

## 2. Verified Benchmark Metrics (CV-Selected, Calibrated & Same-Task)

### Track A (UCI ID 697, `N=4,424`, 5-Fold Stratified CV Selection, Single Holdout `N=885`)
Threshold notation is explicitly disambiguated: **`tau_risk`** (dropout alert cutoff; default calibrated `0.27` vs heuristic `0.42`), **`tau_mastery = 0.60`** (formative concept mastery), **`tau_faith = 0.65`** (RAG grounding guard).

| Model | CV Macro F1 | CV Selection Score | Holdout Acc | Holdout Macro F1 | Dropout Recall (95% CI) | ROC-AUC (95% CI) | Holdout Brier |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Logistic Regression (Selected)** | 0.8498 | **0.8566** | 86.10% | 0.8432 | 81.69% (0.771–0.858) | 0.9133 (0.889–0.933) | 0.1062 |
| CatBoost | 0.8546 | 0.8467 | 85.88% | 0.8381 | 78.17% (0.734–0.825) | 0.9174 (0.895–0.936) | 0.1022 |
| XGBoost | 0.8531 | 0.8453 | 84.97% | 0.8271 | 76.06% (0.712–0.807) | 0.9114 (0.887–0.931) | 0.1039 |
| Random Forest | 0.8425 | 0.8365 | 86.55% | 0.8453 | 78.52% (0.737–0.829) | 0.9118 (0.887–0.933) | 0.1112 |

- **Platt (`sigmoid`) Calibration (`CalibratedClassifierCV` on CV):** Improved CV Brier from `0.099` to `0.091` (vs isotonic `0.0916`). At CV-tuned **`tau_risk = 0.27`**, holdout performance is **Accuracy `84.18%`**, **Dropout Recall `83.80%`** (95% CI: `0.7972–0.8763`), **ROC-AUC `0.9140`**, and **Brier `0.0960`**.
- **Track B Same-Task Comparison (Same 80/20 Binary Split `3,539 / 885`, Stacking Meta-Learner Weights fit on CV):** `early_xgb: 0.2128`, `engage_rf: 0.1174`, `mastery_catboost: 0.1994`, `global_catboost: 0.4704` -> **Accuracy `89.04%`**, **Macro F1 `0.8724`**, **Dropout Recall `80.28%`**, **ROC-AUC `0.9361`** (95% CI: `0.9158–0.9549`), **Brier `0.0827`**. *(Archived 2-class Graduate-vs-Dropout numbers `91.18% / 0.9569` that excluded `794` `"Enrolled"` students are deprecated.)*

### Hybrid RAG Benchmark (`60` Labelled Queries across `68` Corpus Docs)
- **Embedding Model:** `sentence-transformers/all-MiniLM-L6-v2` (ChromaDB Default ONNX in live stack; TF-IDF cosine projection in hermetic offline ablation harness).
- **4-Ablation Prerequisite Ancestor Recall (`Recall@5=1.000`, `MRR=1.000`):** `dense_only: 0.2661` < `bm25_only: 0.2714` < `hybrid_rrf: 0.2839` < **`hybrid_rrf_okf_scaffold: 0.8476`**.
- **Guard Agreement (`n=15` sample):** `100.0%` agreement between lexical grounding (`tau_faith = 0.65`) and secondary NLI entailment check.

---

## 3. Verification Commands

```powershell
# Lint check (uses repo ruff.toml)
python -m ruff check student_success_platform/src app.py

# Full unit, security, RBAC/IDOR, ML calibration, RAG, fairness & feature suite
cd student_success_platform
python -m pytest tests/ -v --tb=short
```

*(Run `python -m ruff check student_success_platform/src app.py` and `pytest tests/ -v --tb=short` to verify latest counts; opt-in live cloud/Docker checks are skipped by default.)*

---

## 4. Limitations & Honest Claims

1. **UCI Dataset vs. Campus Adapter Domain Gap:** Primary ML models (`Logistic Regression` champion and `Track B` 4-model stack) are trained on the public Portuguese polytechnic UCI Dataset ID 697 (`N=4,424`). **No empirical accuracy claim is made on live REVA University student cohorts.** Attendance, IA-1/IA-2, assignment scores, and SGPA views rely on a separated `campus_heuristic_uci_adapter` configured in `platform_config.CAMPUS_HEURISTIC_CONFIG`.
2. **Labeled Synthetic Modules (`SYNTHETIC_DEMO_ONLY` / `SYNTHETIC_DEMO_COHORT`):** `FairnessAuditService` and `ColdStartBootstrapper` operate on seeded synthetic student cohorts with explicit generative assumptions (`seed=2026`). Real demographic fairness and cold-start metrics require longitudinal institutional outcomes.
3. **Methodology Scope Labels:** Recourse uses a **DiCE-inspired** `25x25` constrained L2 grid (not the `dice-ml` library); RAG evaluation is **RAGAS-inspired** (not an external LLM-as-judge API call on every turn); temporal trend classification uses **OLS linear velocity** (no deep sequence/Conv-LSTM neural model); the prerequisite taxonomy (`pacd-curriculum-dag/v2.0`) is an internal project DAG schema; and offline Chroma/vision evaluation degrades gracefully (routing handwritten grading to `FACULTY_REVIEW_REQUIRED` with `recognized_equations=[]` when confidence `< 0.70` or Bedrock is offline).
4. **Deployment Scaling Boundary:** Local state persistence (OTPs, sliding-window rate limits, DPDP privacy consents, conversation history, LMS events, BKT concept mastery, and intervention baseline/rescore outcomes) uses SQLite WAL (`local_state_store.py`), which assumes single-instance / single-worker Uvicorn deployment (`--workers 1`). Multi-replica deployments must substitute Redis or shared PostgreSQL tables.
5. **Privacy & DPDP Act 2023 Guardrails:** Outbound Bedrock/Flux prompts strip SRNs, emails, phone numbers, and names via `privacy_guard.mask_pii_text` and respect per-student `ai_tutor_consent`; data retention policy (`PACD_DATA_RETENTION_DAYS=365`) is documented at `/api/privacy/notice`.
