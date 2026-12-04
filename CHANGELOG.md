# PACD-RAG Architecture Remediation & Feature Changelog

**Scope:** Senior engineering audit remediation across P0 correctness/credibility (`#1–#5`), P0 security/privacy (`#6–#10`), P1 engineering/ML/RAG rigor (`#11–#20`), plus high-impact instructional/ops features (`F1–F8`, `F10`).  
**Verification Baseline:** `ruff check student_success_platform/src app.py scripts/seed_synthetic_demo.py` (`0` errors) and `pytest tests/ -v --tb=short` (verified in final run).

---

## P0 — ML Correctness & Scientific Credibility

### 1. Test-Set Model & Threshold Selection (`CONFIRMED`)
- **Where:** `student_success_platform/src/train_model.py:215–319, 370–436`; `student_success_platform/src/evaluation.py:34–283`; `student_success_platform/models/model_metadata.json`
- **Issue:** Original selection chose Logistic Regression and tuned `tau_risk=0.42` using holdout metrics (`0.8502`), despite CatBoost ranking slightly higher on uncalibrated CV Macro F1 (`0.8546`). Finite-sample noise on `N=885` was unreported.
- **Fix:** Enforced 5-fold Stratified Cross-Validation on `X_train` (`N=3,539`) only (`CV_Selection_Score = 0.40·Recall + 0.35·MacroF1 + 0.25·AUC`, yielding Logistic Regression `0.8566` > CatBoost `0.8467` > XGBoost `0.8453` > Random Forest `0.8365`). Tuned Platt (`sigmoid`) calibration and `tau_risk=0.27` strictly out-of-fold on CV, touched `X_test` (`N=885`) **once**, and added 1,000-resample 95% bootstrap confidence intervals showing model gaps lie within finite-sample noise.

### 2. Track A vs Track B Apples-to-Oranges Comparison (`CONFIRMED`)
- **Where:** `student_success_platform/src/train_model.py:454–525`; `student_success_platform/reports/model_comparison.md:23–28`
- **Issue:** Archived `archive/train_ensemble.py` reported `91.18%` accuracy / `0.9569` AUC by filtering out all `794` `"Enrolled"` rows (binary Graduate vs Dropout) and hardcoding `[0.10, 0.15, 0.35, 0.40]` weights, which was compared against Track A's full 3-class dropout-vs-rest task.
- **Fix:** Refactored Track B (`4-model` Early-Warn XGB + Engage RF + Mastery CatBoost + Champion CatBoost) to train and evaluate on the **exact same** 80/20 binary split (`N=3,539 / N=885`, dropout-vs-rest) with stacking weights learned via 5-fold CV `LogisticRegression` meta-learner (`early_xgb: 0.2128`, `engage_rf: 0.1174`, `mastery_catboost: 0.1994`, `global_catboost: 0.4704`), achieving `89.04%` accuracy, `0.8724` Macro F1, `80.28%` Dropout Recall, `0.9361` ROC-AUC (95% CI: `0.9158–0.9549`), and `0.0827` Brier score. Deprecated notice recorded in `model_comparison.md`.

### 3. UCI vs REVA Campus Domain Mismatch (`CONFIRMED`)
- **Where:** `student_success_platform/src/platform_config.py:33–45`; `academic_recovery_predictor.py:35–141`; `student_success_platform/src/academic_recovery_predictor.py`; `student_success_platform/src/synthetic_campus_data.py:19, 76`; `student_success_platform/src/counterfactual_service.py:5–58`
- **Issue:** UCI 697 training columns differ from live REVA campus features (attendance, IA-1/IA-2, SGPA, assignments), while `academic_recovery_predictor.py` embedded hardcoded score adjustments (`+5.5 IA-2, +2 credits`).
- **Fix:** Explicitly separated `UCI Research Model` (`N=4,424`) from the `campus_heuristic_uci_adapter` everywhere; moved magic parameters into documented `CAMPUS_HEURISTIC_CONFIG` (`platform_config.py`); marked synthetic REVA-like cohorts with `dataset_tag="SYNTHETIC_DEMO_ONLY"`, `is_synthetic=True`, and stated generator assumptions in `synthetic_campus_data.py`.

### 4. Unsupported Research & Spec Claims (`CONFIRMED`)
- **Where:** `student_success_platform/src/temporal_trajectory_service.py:78`; `student_success_platform/src/cold_start_service.py:88`; `student_success_platform/src/streaming_ingestion_service.py:12–86`; `student_success_platform/src/counterfactual_service.py:5`; `student_success_platform/src/rag_benchmark_evaluator.py`; `student_success_platform/src/prerequisite_graph.py` & `data/concept_prerequisites.json`; `student_success_platform/src/fairness_audit_service.py:160`
- **Fix:**
  - Replaced `"Conv-LSTM"` & `"3.8–4.2 week lead time"` claims with honest `ols_linear_velocity_heuristic`.
  - Replaced `"Bayesian risk prior"` with `knn_prior_risk` and tagged cohort outputs `"SYNTHETIC_DEMO_COHORT"`.
  - Replaced unverified `"sub-50ms"` claims with runtime `measured_processing_ms`.
  - Renamed `"RAGAS"` -> `"RAGAS-Inspired"` and `"DiCE"` -> `"DiCE-Inspired 25x25 Constrained L2 Grid"`.
  - Replaced unverified `https://w3id.org/okf/v1` schema reference with custom internal URI `pacd-curriculum-dag/v2.0`.
  - Tagged `FairnessAuditService` outputs `"SYNTHETIC_DEMO_ONLY"`.

### 5. Documentation & Threshold Disambiguation Errors (`CONFIRMED`)
- **Where:** `student_success_platform/src/platform_config.py:25–27`; `student_success_platform/src/prerequisite_graph.py:251–281`; `student_success_platform/src/rag_guard_service.py:24`; `scratch/generate_charts.py:115`; `scratch/build_analysis_pdf.py`
- **Issue:** `τ` referred ambiguously to three thresholds (`0.42`, `0.60`, `0.65`); Figure 4 right chart was mislabeled `"Bloom's Cognitive Distribution (112 Edges)"` while plotting concept counts (`68`); PDF Section 3 vs Section 10 contradicted on simulated components.
- **Fix:** Renamed across code, API payloads, charts, and analysis PDF to `tau_risk` (`TAU_RISK`), `tau_mastery` (`TAU_MASTERY=0.60`), and `tau_faith` (`TAU_FAITHFULNESS=0.65`). Corrected Figure 4 chart title to `"Bloom's Cognitive Distribution (68 Concepts)"` and aligned architecture report sections with the remediated codebase and CV-calibrated metrics.

---

## P0 — Application & Data Security

### 6. Dynamic SQL String Interpolation (`CONFIRMED`)
- **Where:** `student_success_platform/src/sql_builder.py`; `student_success_platform/src/fluxbase_client.py:83`; `agent_orchestrator.py`, `academic_ingest_tool.py`, `syllabus_indexer_tool.py`, `subject_rag_engine.py`, `weak_topic_rag_engine.py`, `automated_pipeline.py`, `assignment_manager_tool.py`, `report_generator_tool.py`, `omni_assistant_engine.py`, and routers (`auth_router`, `student_router`, `faculty_router`, `uploads_router`).
- **Fix:** Implemented `sql_builder.py` (`validate_identifier`, `sanitize_text_value`, `format_sql_literal`, `render_sql`, `build_safe_update`) with strict identifier whitelisting, NULL-byte/NaN/Inf rejection, and `:param` binding; replaced all `execute_query(f"...")` sites with `execute_safe(sql_template, params)` (`Select-String` verified 0 remaining dynamic `execute_query` f-strings) and added SQLi unit tests (`tests/test_security_core.py`, `tests/test_fluxbase.py`).

### 7. Hardcoded Fallback JWT Secret & Absolute Windows Paths (`CONFIRMED`)
- **Where:** `student_success_platform/src/auth_service.py:62–75`; `student_success_platform/src/platform_config.py`; `academic_recovery_predictor.py`; `student_success_platform/src/routers/deps.py`
- **Fix:** `get_jwt_secret()` fails closed with `RuntimeError` if `JWT_SECRET_KEY` is missing or matches weak defaults (and enforces >=16 chars). Replaced hardcoded Windows `C:\...` model directories with `Path(__file__).resolve()`-relative `DEFAULT_MODELS_DIR`.

### 8. Public `/uploads` Static Mount Exposing Student Files (`CONFIRMED`)
- **Where:** `student_success_platform/src/api_server.py`; `student_success_platform/src/routers/uploads_router.py:33–84`; `js/auth_client.js`
- **Fix:** Removed public `StaticFiles(directory=UPLOADS_DIR)` mount from `/uploads`. Served `/api/uploads/{filepath:path}` and legacy `/uploads/{filepath:path}` exclusively via authenticated `_authorize_upload_filepath()` enforcing path traversal confinement plus SRN ownership (`403` cross-student) or faculty/admin role. Updated frontend downloads to fetch via Bearer token Blob hydration (`pacdDownloadProtectedFile` / `pacdHydrateProtectedMedia`).

### 9. In-Memory OTP, Weak JWT Lifetimes, Missing RBAC & IDOR (`CONFIRMED`)
- **Where:** `student_success_platform/src/auth_service.py:106–165, 341–505`; `student_success_platform/src/local_state_store.py`; `student_success_platform/src/routers/auth_router.py:31–65`; `student_success_platform/src/routers/deps.py`; `student_success_platform/src/routers/student_router.py`; `faculty_router.py`; `logs_router.py`; `pipeline_router.py`; `agent_router.py`; `research_router.py`
- **Fix:**
  - Persisted HMAC-SHA256 hashed OTPs in SQLite WAL (`state_store`), `<=5 min` TTL (`OTP_TTL_SECONDS=300`), max 5 failed attempts with lockout, single-use invalidation on success, and sliding-window rate limiting on both OTP requests (`OTP_RATE_LIMIT_MAX=3/300s`) and logins (`LOGIN_RATE_LIMIT_MAX=5/300s`). `PACD_EXPOSE_DEV_OTP` defaults to `"false"`.
  - Shortened access JWT TTL to `30 min` + added `7 day` refresh JWT with `token_type` enforcement and `/api/auth/refresh`.
  - Added RBAC (`get_current_user`, `verify_faculty_privileges`) and IDOR ownership guards (`verify_student_access`) across `/api/student/*`, `/api/faculty/*`, `/api/pipeline/*`, `/api/logs/*`, `/api/agent/*`, `/api/assignments/*`, `/api/reports/*` (verified in `tests/test_rbac_idor_routes.py`).

### 10. Student PII Sent Unmasked to External LLMs (DPDP Act 2023) (`CONFIRMED`)
- **Where:** `student_success_platform/src/privacy_guard.py:28–82`; `aws_bedrock_service.py:67–68`; `flux_ai_service.py:22, 85`; `omni_assistant_engine.py:1568`; `student_success_platform/src/routers/uploads_router.py:85–115`; `student.html` & `js/student.js`
- **Fix:** Added `mask_pii_text()` and `mask_messages_for_llm()` before external Bedrock/Flux calls (redacting SRNs, emails, phone numbers, and student names); added per-student persistent `ai_tutor_consent` toggle (`GET/POST /api/student/{srn}/privacy-consent`), DPDP retention policy metadata (`DATA_RETENTION_DAYS=365`, `/api/privacy/notice`), and `403` enforcement when consented out.

---

## P1 — Engineering Quality & Infrastructure

### 11. Legacy Bedrock Model ID (`CONFIRMED`)
- **Where:** `student_success_platform/src/platform_config.py:48–52`; `aws_bedrock_service.py:26, 36, 41`; `assignment_manager_tool.py:30, 563`
- **Fix:** Replaced hardcoded `claude-3-5-sonnet-20240620` with env-configurable `AWS_BEDROCK_MODEL_ID` defaulting to `us.anthropic.claude-sonnet-4-5-20250929-v1:0`, keeping Flux AI and local deterministic fallbacks intact.

### 12. EOL Python 3.10, Unpinned ChromaDB Image & Missing Lockfile (`CONFIRMED`)
- **Where:** `Dockerfile:3`; `docker-compose.yml:33`; `requirements.lock`
- **Fix:** Upgraded Docker base image to `python:3.12-slim`, pinned ChromaDB image to `chromadb/chroma:1.5.9`, and generated `requirements.lock`.

### 13. Dual Ports (`:8000`/`:8002`), Unused MySQL Container & Node Subprocess Mailer (`CONFIRMED`)
- **Where:** `app.py:4, 24`; `Dockerfile:23`; `docker-compose.yml:2`; `student_success_platform/src/python_mailer.py:87`; `notification_service.py`
- **Fix:** Standardized on a single Uvicorn listener (`:8002`); removed unused `mysql` service from `docker-compose.yml`; replaced shell/Node `smtp_mailer.js` subprocess dispatch with native Python `smtplib` (`python_mailer.py`, zero shell invocation).

### 14. Monolithic `api_server.py` (2,754 lines) & Duplicated `index.html` (2,595 lines) (`CONFIRMED`)
- **Where:** `student_success_platform/src/api_server.py` (`128` lines); `student_success_platform/src/routers/{auth,uploads,student,faculty,pipeline,logs,research,agent,assignments,pages}_router.py`; `index.html` (`~185` lines); `js/auth_client.js`
- **Fix:** Split `api_server.py` into 10 modular FastAPI routers + shared `deps.py` & `schemas.py`; deduplicated `index.html` into a lightweight Unified Portal Gateway routing authenticated users to dedicated `/student` and `/faculty` dashboards sharing `js/auth_client.js`.

### 15. Docker-Only CI & Script Test Runners (`CONFIRMED`)
- **Where:** `.github/workflows/docker-build.yml:14–47`; `student_success_platform/tests/*.py`; `student_success_platform/run_step1_tests.py`..`run_part4_tests.py`
- **Fix:** Added `lint-and-test` GitHub Actions job running `ruff check student_success_platform/src app.py` + `pytest tests/ -v --tb=short` before `build-and-push` on PRs/pushes; added repo `ruff.toml`; converted standalone `run_*_tests.py` scripts to delegate to `pytest` and upgraded tests (`test_ml_pipeline_parts1_to_3.py`, `test_security_core.py`, `test_rbac_idor_routes.py`, `test_rag_and_fairness_p1.py`, `test_features_f1_to_f8.py`).

### 16. SQL Comment Cache-Busting Hack `/* edge_nonce=... */` (`CONFIRMED — Fluxbase Limitation`)
- **Where:** `student_success_platform/src/fluxbase_client.py:95–115`; `student_success_platform/src/api_server.py:99`
- **Fix & Empirical Finding:** Added standard `Cache-Control: no-store, no-cache, must-revalidate` HTTP headers on both FastAPI responses and `FluxbaseClient`. Live testing against `https://fluxbasedb.me/api/execute-sql` demonstrated that Fluxbase's edge/query cache ignores HTTP `Cache-Control` headers and URL query strings (`?_t=`), returning stale rows from previous `SELECT` queries with different literals (e.g., returning `USR_807` for subsequent `USR_FAC01` / `USR_ADMIN` queries). Therefore `execute_query` attaches a `/* req_<12hex> */` wire prefix on read queries (`SELECT`/`WITH`/`SHOW`) to guarantee cross-user read isolation.

### 17. Volatile In-RAM State (`CONFIRMED`)
- **Where:** `student_success_platform/src/local_state_store.py`; `auth_service.py`; `conversation_memory_service.py:17–49`; `lms_engagement_service.py:16–52`; `streaming_ingestion_service.py:17`
- **Fix:** Backed OTPs, rate-limit counters, DPDP privacy consents, conversation turns, LMS telemetry events, streaming alerts, BKT concept mastery, and intervention outcomes with SQLite WAL (`local_state_store.py`). Documented single-host SQLite concurrency boundary (multi-replica deployments should plug in Redis/PostgreSQL).

---

## P1 — ML Calibration, RAG Evaluation & Fairness Rigor

### 18. Probability Calibration, Brier Score & `tau_risk` Justification (`CONFIRMED`)
- **Where:** `student_success_platform/src/train_model.py:285–401`; `student_success_platform/src/evaluation.py:283–345`; `student_success_platform/reports/figures/{calibration_reliability_curve,threshold_recall_vs_alert_load}.png`
- **Fix:** Selected Platt (`sigmoid`) calibration on 5-fold CV (CV Brier `0.0910` vs raw `0.0990`, isotonic `0.0916`); swept CV thresholds plotting recall-vs-alert-load to select `tau_risk=0.27` (holdout calibrated `@0.27`: Accuracy `84.18%`, Dropout Recall `83.80%` [95% CI `0.7972–0.8763`], ROC-AUC `0.9140`, Brier `0.0960`).

### 19. 60-Query 4-Ablation RAG Benchmark & NLI Grounding Agreement (`CONFIRMED`)
- **Where:** `student_success_platform/src/rag_benchmark_evaluator.py:8–221`; `student_success_platform/src/rag_guard_service.py:54–142`; `student_success_platform/src/platform_config.py:54–57`
- **Fix:** Expanded evaluation from 10 to **60** labelled queries over **68** corpus documents across Units 1–4; benchmarked 4 ablations (`dense_only`, `bm25_only`, `hybrid_rrf`, `hybrid_rrf_okf_scaffold`), proving OKF prerequisite scaffolding raises Prerequisite Ancestor Recall from `0.2661` (dense) / `0.2714` (BM25) / `0.2839` (hybrid RRF) to `0.8476` (`Recall@5=1.000`, `MRR=1.000`). Named embedding model (`sentence-transformers/all-MiniLM-L6-v2`) with honest hermetic TF-IDF probe note; added `evaluate_grounding_nli_sample()` reporting `100%` lexical-vs-NLI agreement (`n=15` sample).

### 20. Labelled Synthetic Fairness Audit & Mitigation Trade-Off (`CONFIRMED`)
- **Where:** `student_success_platform/src/fairness_audit_service.py:39–167`
- **Fix:** Audited a stratified test split (`N=300`) from `SYNTHETIC_DEMO_ONLY` (`seed=2026`, logistic model trained on separate split) across `gender`, `quota`, and `domicile` at `tau_risk=0.42`. Identified quota FPR gap (`0.0929`, DIR `0.7617`) and applied validation-fit Equalized Opportunity per-group thresholds (`COMEDK: 0.57`, `KCET_Merit: 0.66`, `Management_Quota: 0.64`), reducing `max_fpr_gap` from `0.0929` to `0.0106`, raising overall accuracy (`0.9333 -> 0.9533`), and trimming alert load (`27.33% -> 23.33%`), at the explicitly documented trade-off of `-4.69 pp` overall recall (`0.9844 -> 0.9375`) and higher `max_tpr_gap` (`0.0244 -> 0.1111`).

---

## Implemented High-Impact Features (`F1–F8`, `F10`)

- **F1 — Concept-Mastery DAG Heatmap (`js/dag_heatmap.js`, `student_router.py:318`, `faculty_router.py:396`):** Interactive SVG DAG visualization showing student mastered/borderline/weak nodes + topological path to target concept and faculty class-wide bottleneck rates per node.
- **F2 — Prerequisite-Aware BKT Adaptive Quiz (`src/bkt_mastery_service.py`, `student_router.py:341, 388`):** Standard Bayesian Knowledge Tracing (`P(L)` update persisted per student/concept in SQLite) that always targets the earliest unmastered (`< tau_mastery = 0.60`) upstream ancestor first.
- **F3 — Closed-Loop Intervention Outcome Tracking (`local_state_store.py:374`, `faculty_router.py:293, 338, 372`):** Persists baseline risk & attendance when faculty logs an intervention and provides `POST /api/faculty/interventions/{outcome_id}/rescore` + outcome delta UI table.
- **F4 — Claude Vision Rubric Grader w/ Honest Review Routing (`assignment_manager_tool.py:346, 511`):** Sends handwritten image bytes via AWS Bedrock multimodal Messages API with structured rubric JSON parsing; low confidence (`< 0.70`) or offline invocations honestly return `recognized_equations=[]` and `status="FACULTY_REVIEW_REQUIRED"` (no fabricated equations).
- **F5 — Calibrated Uncertainty & Abstention Band (`routers/deps.py:293`):** Labels standing responses `high`/`medium`/`low` confidence by distance from `TAU_RISK` and surfaces `abstain_to_mentor` when predictions lie near the decision boundary.
- **F6 — Plain-Language SHAP & Recourse Summary (`student_router.py:72`):** Converts SHAP top risk drivers and delta risk context into 2–3 jargon-free advisor/student sentences.
- **F7 — AI Ops Telemetry Dashboard (`auth_service.py:627`, `logs_router.py:33`, `faculty.html`, `js/faculty.js`):** Computes live call count, avg/p95 latency, Bedrock -> Flux -> Local fallback rate, faithfulness guard rejection rate, and blended cost/call from `ai_call_log`.
- **F8 — Remedial Plan Calendar Export (`student_router.py:440`):** Exports personalized 5-day prerequisite study schedules as RFC 5545 `.ics` calendar downloads.
- **F10 — One-Command Demo & Synthetic Seeder (`scripts/seed_synthetic_demo.py`, `DEMO.md`):** Idempotent synthetic state seeder (`SYNTHETIC_DEMO_ONLY`) paired with a 2-minute live walkthrough guide alongside `docker compose up --build`.
