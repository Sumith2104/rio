# Fluxbase PostgreSQL Migration & Seed Scripts (`/fluxbase`)

Fluxbase automatically discovers and executes every `.sql` file in this directory in alphabetical order against the project PostgreSQL database:

1. [`01_schema.sql`](01_schema.sql) — Idempotent DDL (`CREATE TABLE IF NOT EXISTS`) for all **22** application tables plus lookup indexes:
   - Core Institutional: `departments`, `faculty`, `courses`, `students`, `course_enrollments`
   - Curriculum DAG & Materials: `curriculum_concepts`, `concept_prerequisites`, `learning_materials`, `student_assessment_records`
   - Advising & Agentic Workflows: `faculty_interventions`, `academic_advising_logs`, `assignments`, `student_assignments`, `agent_execution_jobs`, `student_attendance_logs`, `student_chat_messages`
   - Auth, Observability & Remediation: `platform_users`, `audit_logs`, `data_change_log`, `ai_call_log`, `ia_question_scores`, `student_study_plans`
2. [`02_seed_curriculum_dag.sql`](02_seed_curriculum_dag.sql) — Seeds `DEPT_CIT` / `DEPT-CSE-01`, courses (`AIML-401`, `AIML-402`), all curriculum concepts, and all **112** directed prerequisite edges from `student_success_platform/data/concept_prerequisites.json`.
3. [`03_seed_users_and_academics.sql`](03_seed_users_and_academics.sql) — Seeds synthetic demo faculty (`FAC_AIML_01..03`), students (`R24EA807`, `R24EA801`, `R24EA842`, `R24EA818`, `R24EA895`), **9** `platform_users` login accounts (bcrypt hashed), sample `course_enrollments`, `ia_question_scores`, `assignments`, `faculty_interventions`, `academic_advising_logs`, `ai_call_log`, and starter `learning_materials`.

### Synthetic Demo Credentials (`SYNTHETIC_DEMO_ONLY`)
- **Students & Faculty:** Password `password123` (e.g., `sumith.u@reva.edu.in` / `STU-807` / `R24EA807`, `vikram.p@reva.edu.in` / `R24EA818`, `ramesh.kumar@reva.edu.in` / `FAC_AIML_01`)
- **Admin:** `admin@reva.edu.in` / password `admin123`
