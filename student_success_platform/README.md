# AI-Powered Agentic Smart Campus Intelligence & Student Success Platform (PACD-RAG)

**Part 1: Student Data Preprocessing & Validation**  
**Part 2: Machine Learning Student Risk Modeling, CV Selection & Calibration**  
**Part 3: Model Explainability with SHAP & DiCE-Inspired Recourse**  
**Part 4: Curriculum Prerequisite Knowledge Graph (`pacd-curriculum-dag/v2.0`) & BKT Adaptive Mastery**  
**Parts 5–8: Hybrid Prerequisite-Aware RAG, Bedrock/Flux Multi-Agent Co-Pilot, Hardened Modular FastAPI, Unified Student/Faculty Portals**

* **Author:** Sumith U (`R24EA807`) | B.Tech CSE (AI & ML), School of Computing & Information Technology, REVA University, Bengaluru
* **Reference Corpora:** UCI Machine Learning Repository Dataset ID 697 (`4,424` records) & Internal Course Curriculum Corpus (`68` concepts, `112` edges)
* **Audit Remediation Log:** See [../CHANGELOG.md](file:///c:/Users/sumit/Downloads/rio/CHANGELOG.md)

---

## 1. Remediated System Architecture Summary

```mermaid
flowchart LR
    U["Unified Gateway /student & /faculty"] --> API["Modular FastAPI Routers (src/routers/* :8002)"]
    API --> AUTH["Fail-Closed JWT (30m + 7d Refresh) & SQLite WAL OTP/RBAC"]
    API --> ML["Calibrated LogReg + Same-Task Track B Stack (UCI 697)"]
    API --> DAG["NetworkX DAG (68 nodes / 112 edges) + BKT Mastery"]
    API --> RAG["Hybrid BM25 + ChromaDB RRF + Ancestor Scaffold + Guard"]
    RAG --> LLM["DPDP PII Masker -> AWS Bedrock (Claude Sonnet 4.5) / Flux / Local"]
    API --> DB["Parameterized SQLite WAL + Fluxbase REST (sql_builder)"]
```

---

## 2. Verified ML, Calibration, RAG & Fairness Metrics

### 2.1 Track A vs. Track B (UCI Dataset ID 697 — Strict CV Selection, `N=3,539` Train / `N=885` Holdout)

| Model / Protocol | CV Macro F1 | CV Score | Holdout Acc | Holdout Macro F1 | Dropout Recall (95% CI) | ROC-AUC (95% CI) | Brier |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Logistic Regression (CV Selected)** | 0.8498 | **0.8566** | 86.10% | 0.8432 | 81.69% (0.771–0.858) | 0.9133 (0.889–0.933) | 0.1062 |
| CatBoost | 0.8546 | 0.8467 | 85.88% | 0.8381 | 78.17% (0.734–0.825) | 0.9174 (0.895–0.936) | 0.1022 |
| XGBoost | 0.8531 | 0.8453 | 84.97% | 0.8271 | 76.06% (0.712–0.807) | 0.9114 (0.887–0.931) | 0.1039 |
| Random Forest | 0.8425 | 0.8365 | 86.55% | 0.8453 | 78.52% (0.737–0.829) | 0.9118 (0.887–0.933) | 0.1112 |
| **Track A Calibrated (`tau_risk=0.27`)** | — | — | 84.18% | — | 83.80% (0.7972–0.8763) | 0.9140 | 0.0960 |
| **Track B Ensemble (Same Binary Task, `@0.50`)** | — | — | **89.04%** | **0.8724** | 80.28% | **0.9361** (0.9158–0.9549) | **0.0827** |

- **Probability Calibration (`train_model.py`):** Platt scaling (`sigmoid`) beat isotonic regression (`0.0910` vs `0.0916` CV Brier; raw `0.0990`).
- **Track B Meta-Learner Weights (CV-Fit):** `early_xgb: 0.2128`, `engage_rf: 0.1174`, `mastery_catboost: 0.1994`, `global_catboost: 0.4704`.
- **Disambiguated Threshold Symbols:** `tau_risk` (early-warning risk cutoff: `0.27` CV-calibrated / `0.42` configurable campus heuristic default), `tau_mastery = 0.60` (concept quiz/BKT mastery), `tau_faith = 0.65` (RAG grounding guard).

### 2.2 Hybrid RAG 4-Ablation & Grounding Benchmark (`60` Queries / `68` Docs)

- **Embedding Model:** `sentence-transformers/all-MiniLM-L6-v2` (ChromaDB Default ONNX; hermetic unit benchmark uses L2-normalized TF-IDF projection).

| Retrieval Mode | Recall@3 | Recall@5 | MRR | Prerequisite Ancestor Recall | Mean Lexical Faithfulness | Lexical-vs-NLI Agreement (`n=15`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `dense_only` | 1.000 | 1.000 | 1.000 | 0.2661 | 1.000 | 1.000 |
| `bm25_only` | 1.000 | 1.000 | 1.000 | 0.2714 | 1.000 | 1.000 |
| `hybrid_rrf` | 1.000 | 1.000 | 1.000 | 0.2839 | 1.000 | 1.000 |
| **`hybrid_rrf_okf_scaffold`** | **1.000** | **1.000** | **1.000** | **0.8476** | **1.000** | **1.000** |

### 2.3 Synthetic Cohort Fairness Audit & Mitigation Trade-Off (`SYNTHETIC_DEMO_ONLY`, `N=300` Test Split)

- **Baseline at `tau_risk = 0.42`:** `gender` (`TPR gap = 0.0270`, `FPR gap = 0.0062`, `DIR = 0.9202`), `domicile` (`TPR gap = 0.0244`, `FPR gap = 0.0593`, `DIR = 0.8333`), `quota` (`TPR gap = 0.0244`, `FPR gap = 0.0929`, `DIR = 0.7617` — below 4/5ths threshold).
- **Equalized Opportunity Threshold Mitigation on `quota`** (fit on validation split: `COMEDK: 0.57`, `KCET_Merit: 0.66`, `Management_Quota: 0.64`):
  - **Improvement:** `quota FPR gap` dropped `0.0929 -> 0.0106`; overall accuracy increased `0.9333 -> 0.9533` (`+2.00 pp`); advisor alert volume decreased `27.33% -> 23.33%`.
  - **Documented Trade-Off:** Overall cohort recall dropped `0.9844 -> 0.9375` (`-4.69 pp`) and `quota TPR gap` rose `0.0244 -> 0.1111` (due to small `at_risk` subgroup size `n=5` in `Management_Quota`), keeping strict parity sensitive to small-N synthetic sampling.

---

## 3. Directory Highlights & Verified Test Suites

```text
student_success_platform/
├── data/                        # UCI ID 697 splits + concept_prerequisites.json + curriculum_corpus.json
├── models/                      # selected_model_pipeline.joblib, calibrated_model_pipeline.joblib, model_metadata.json
├── reports/                     # model_comparison.md + figures/ (calibration_reliability_curve.png, threshold_recall_vs_alert_load.png)
├── src/
│   ├── api_server.py            # Modular FastAPI assembly + HTTP Cache-Control middleware
│   ├── routers/                 # auth, uploads, student, faculty, pipeline, logs, research, agent, assignments, pages
│   ├── sql_builder.py           # Identifier whitelist & bound-parameter SQL builder
│   ├── auth_service.py          # Fail-closed JWT (30m/7d) + SQLite HMAC OTP + login rate limits
│   ├── privacy_guard.py         # DPDP Act 2023 PII masking before LLM egress
│   ├── bkt_mastery_service.py   # F1/F2 BKT per-concept mastery + prerequisite-first drill selector
│   ├── local_state_store.py     # SQLite WAL persistence (OTPs, consents, BKT, LMS, intervention outcomes)
│   └── train_model.py           # CV-only selection, calibration & same-task Track B runner
└── tests/                       # Unified pytest suite (42 passed, 3 external-service tests opt-in skipped)
```

### Run Verification Suite

```powershell
# Lint (repo ruff.toml)
python -m ruff check student_success_platform/src app.py

# Unified pytest suite
cd student_success_platform
python -m pytest tests/ -v --tb=short
```

| Test Module | Coverage | Verified Result |
| :--- | :--- | :--- |
| `tests/test_security_core.py` | SQLi escaping, fail-closed JWT, refresh tokens, OTP expiry/lockout/rate-limit, PII masking, relative paths | **9 passed** |
| `tests/test_rbac_idor_routes.py` | Unauthenticated `401`, student IDOR `403`, `/uploads` protection, DPDP consent gate, `/api/research/model-card` | **5 passed** |
| `tests/test_prerequisite_graph.py` | 68-node / 112-edge DAG acyclicity, topological sort, canonical chains, ancestral deficit tracing | **8 passed** |
| `tests/test_ml_pipeline_parts1_to_3.py` | UCI anti-leakage splits, CV model & `tau_risk` selection, Platt calibration, Track B same-task comparison, SHAP/reliability artifacts | **3 passed** |
| `tests/test_rag_and_fairness_p1.py` | 60-query 4-ablation RAG evaluation, lexical-vs-NLI guard agreement, synthetic fairness audit & mitigation | **3 passed** |
| `tests/test_features_f1_to_f8.py` | F1 DAG heatmap, F2 BKT quiz, F3 interventions, F4 vision, F5/F6/F8, F7 AI Ops metrics, F10 demo seed | **6 passed** |
| `tests/test_api_endpoints.py` | Student & faculty authenticated API workflows | **2 passed** |
| `tests/test_vector_db.py`, `test_fluxbase.py`, `test_flux_ai.py` | ChromaDB semantic collections/filtering, offline Fluxbase SQL safety, offline PII fallback (`RUN_LIVE_CLOUD_TESTS` / `RUN_DOCKER_TESTS` optional) | **6 passed, 3 skipped** |

---

## 4. Limitations & Honest Claims

1. **No Measured Accuracy Claim on Live REVA Cohorts:** Supervised ML training uses UCI Dataset ID 697 (Portuguese polytechnic students). Because longitudinal historical REVA outcomes are not collected yet, live campus metrics (`Attendance`, `IA-1`, `IA-2`, `SGPA`) flow through a clearly separated heuristic adapter (`CAMPUS_HEURISTIC_CONFIG`) rather than claiming validated predictive accuracy on REVA cohorts.
2. **Explicitly Labeled Synthetic Datasets:** Fairness audit subgroups (`gender`, `quota`, `domicile`) and cold-start priors (`ColdStartBootstrapper`) rely on seeded synthetic generators (`SYNTHETIC_DEMO_ONLY`, `SYNTHETIC_DEMO_COHORT`, `seed=2026`). Findings validate pipeline mechanics and calibration behavior under stated assumptions—not real demographic disparity rates.
3. **Methodology Scope & Honest Method Names:**
   - **DiCE-Inspired Grid Search:** Exhaustive `25x25` grid over constrained features rather than external `dice-ml` optimization.
   - **RAGAS-Inspired + NLI Guard Sample:** Custom lexical overlap benchmark (`tau_faith = 0.65`) paired with a secondary NLI check on a sampled subset (`n=15`); hermetic unit evaluation simulates dense vectors via normalized TF-IDF when Docker Chroma is not attached.
   - **Temporal OLS Trajectory (`ols_linear_velocity_heuristic`):** Uses linear regression slope (`numpy.polyfit`), not a Conv-LSTM neural network.
   - **Internal DAG Schema (`pacd-curriculum-dag/v2.0`):** Internal JSON specification rather than an external W3C `w3id.org` standard.
   - **Claude Vision Grading Fallback:** Uses AWS Bedrock multimodal image invocation when configured; offline calls or confidence `< 0.70` return `recognized_equations=[]` and `FACULTY_REVIEW_REQUIRED` rather than synthetic equations.
4. **Single-Host SQLite WAL Concurrency Boundary:** `LocalStateStore` eliminates volatile in-RAM loss across restarts on one Uvicorn worker (`--workers 1`), but multi-worker or horizontal container scaling requires migrating state tables to PostgreSQL/Redis.
5. **Non-Punitive Advisor Intent & DPDP Compliance:** All risk tiers, uncertainty abstention flags (`abstain_to_mentor`), and `tau_mastery=0.60` diagnostics are supportive faculty/mentor cues; PII masking (`privacy_guard.py`) and per-student consent toggles enforce India DPDP Act 2023 data minimization principles.
