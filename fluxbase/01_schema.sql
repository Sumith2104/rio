-- =============================================================================
-- PACD-RAG / Smart Campus Intelligence Platform — Complete PostgreSQL Schema
-- =============================================================================
-- Auto-discovered by Fluxbase from /fluxbase/*.sql (executed alphabetically).
-- All DDL statements use IF NOT EXISTS / safe defaults for idempotent re-runs.
-- =============================================================================

-- 1. Academic Departments
CREATE TABLE IF NOT EXISTS departments (
    department_id VARCHAR(32) PRIMARY KEY,
    department_name VARCHAR(255) NOT NULL,
    school VARCHAR(255) NOT NULL,
    dean_name VARCHAR(128),
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- 2. Faculty Profiles & Advisors
CREATE TABLE IF NOT EXISTS faculty (
    faculty_id VARCHAR(32) PRIMARY KEY,
    department_id VARCHAR(32) REFERENCES departments(department_id) ON DELETE SET NULL,
    department VARCHAR(128) NOT NULL DEFAULT 'School of CIT',
    name VARCHAR(255) NOT NULL,
    email VARCHAR(255) UNIQUE NOT NULL,
    designation VARCHAR(128) NOT NULL,
    phone VARCHAR(32),
    specialization VARCHAR(255),
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- 3. Courses / Subjects
CREATE TABLE IF NOT EXISTS courses (
    course_id VARCHAR(32) PRIMARY KEY,
    course_title VARCHAR(255) NOT NULL,
    department_id VARCHAR(32) REFERENCES departments(department_id) ON DELETE SET NULL,
    credits INT DEFAULT 4,
    semester INT NOT NULL,
    academic_year VARCHAR(32) DEFAULT '2026-2027',
    syllabus_overview TEXT,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- 4. Student Master Records
CREATE TABLE IF NOT EXISTS students (
    srn VARCHAR(32) PRIMARY KEY,
    student_name VARCHAR(255) NOT NULL,
    email VARCHAR(255) UNIQUE NOT NULL,
    department_id VARCHAR(32) REFERENCES departments(department_id) ON DELETE SET NULL,
    program VARCHAR(128) NOT NULL,
    semester INT NOT NULL,
    section VARCHAR(8) NOT NULL,
    assigned_advisor_id VARCHAR(32) REFERENCES faculty(faculty_id) ON DELETE SET NULL,
    risk_level VARCHAR(32) DEFAULT 'LOW',
    dropout_probability FLOAT DEFAULT 0.0,
    curricular_units_approved INT DEFAULT 0,
    attendance_rate FLOAT DEFAULT 85.0,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- 5. Course Enrollments & Assessment Vectors
CREATE TABLE IF NOT EXISTS course_enrollments (
    enrollment_id SERIAL PRIMARY KEY,
    srn VARCHAR(32) REFERENCES students(srn) ON DELETE CASCADE,
    course_id VARCHAR(32) REFERENCES courses(course_id) ON DELETE CASCADE,
    semester INT NOT NULL,
    ia1_score FLOAT DEFAULT 0.0,
    ia2_score FLOAT DEFAULT 0.0,
    assignment_score FLOAT DEFAULT 0.0,
    exam_score FLOAT DEFAULT 0.0,
    attendance_pct FLOAT DEFAULT 85.0,
    overall_grade VARCHAR(8) DEFAULT 'In-Progress',
    UNIQUE(srn, course_id, semester)
);

-- 6. Curriculum Concept Catalog (68-node DAG)
CREATE TABLE IF NOT EXISTS curriculum_concepts (
    concept_id VARCHAR(64) PRIMARY KEY,
    course_id VARCHAR(32) REFERENCES courses(course_id) ON DELETE CASCADE,
    unit_name VARCHAR(128) NOT NULL,
    concept_name VARCHAR(255) NOT NULL,
    difficulty_level VARCHAR(32) DEFAULT 'Intermediate',
    description TEXT
);

-- 7. Directed Prerequisite Dependencies (112 edges)
CREATE TABLE IF NOT EXISTS concept_prerequisites (
    prereq_id SERIAL PRIMARY KEY,
    source_prereq_id VARCHAR(64) REFERENCES curriculum_concepts(concept_id) ON DELETE CASCADE,
    target_dependent_id VARCHAR(64) REFERENCES curriculum_concepts(concept_id) ON DELETE CASCADE,
    relationship_type VARCHAR(64) DEFAULT 'prerequisite',
    description TEXT,
    UNIQUE(source_prereq_id, target_dependent_id)
);

-- 8. Learning Materials (Subject-Scoped RAG Source Documents)
CREATE TABLE IF NOT EXISTS learning_materials (
    material_id VARCHAR(64) PRIMARY KEY DEFAULT ('MAT_' || substr(md5(random()::text || clock_timestamp()::text), 1, 12)),
    course_id VARCHAR(32) REFERENCES courses(course_id) ON DELETE CASCADE,
    unit_name VARCHAR(128) NOT NULL,
    concept_id VARCHAR(64) REFERENCES curriculum_concepts(concept_id) ON DELETE SET NULL,
    material_type VARCHAR(64) NOT NULL,
    title VARCHAR(255) NOT NULL,
    content_text TEXT NOT NULL,
    file_name VARCHAR(255),
    uploaded_by_faculty_id VARCHAR(32) REFERENCES faculty(faculty_id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- 9. Formative Assessment Records (BKT & Adaptive Quiz Persistence)
CREATE TABLE IF NOT EXISTS student_assessment_records (
    record_id SERIAL PRIMARY KEY,
    srn VARCHAR(32) REFERENCES students(srn) ON DELETE CASCADE,
    course_id VARCHAR(32) REFERENCES courses(course_id) ON DELETE CASCADE,
    concept_id VARCHAR(64) REFERENCES curriculum_concepts(concept_id) ON DELETE CASCADE,
    score FLOAT NOT NULL,
    is_needs_review BOOLEAN NOT NULL DEFAULT FALSE,
    attempt_timestamp TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- 10. Faculty Counseling & Remediation Interventions
CREATE TABLE IF NOT EXISTS faculty_interventions (
    intervention_id SERIAL PRIMARY KEY,
    srn VARCHAR(32) REFERENCES students(srn) ON DELETE CASCADE,
    faculty_id VARCHAR(32) REFERENCES faculty(faculty_id) ON DELETE SET NULL,
    course_id VARCHAR(32) REFERENCES courses(course_id) ON DELETE SET NULL,
    intervention_type VARCHAR(128) NOT NULL,
    action_notes TEXT NOT NULL,
    status VARCHAR(32) DEFAULT 'Open',
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- 11. Legacy Academic Advising Logs (Compatibility Table)
CREATE TABLE IF NOT EXISTS academic_advising_logs (
    log_id SERIAL PRIMARY KEY,
    srn VARCHAR(32) REFERENCES students(srn) ON DELETE CASCADE,
    faculty_id VARCHAR(32) REFERENCES faculty(faculty_id) ON DELETE SET NULL,
    intervention_type VARCHAR(128) NOT NULL,
    notes TEXT NOT NULL,
    status VARCHAR(32) DEFAULT 'Open',
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- 12. Platform Authentication Users (Student, Faculty, Admin)
CREATE TABLE IF NOT EXISTS platform_users (
    user_id VARCHAR(50) PRIMARY KEY,
    email VARCHAR(100) UNIQUE NOT NULL,
    hashed_password VARCHAR(255) NOT NULL,
    role VARCHAR(20) NOT NULL CHECK (role IN ('student', 'faculty', 'admin')),
    entity_id VARCHAR(50) NOT NULL,
    display_name VARCHAR(100) NOT NULL,
    department VARCHAR(50) DEFAULT 'AI & ML',
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- 13. Security & Access Audit Logs
CREATE TABLE IF NOT EXISTS audit_logs (
    log_id BIGSERIAL PRIMARY KEY,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    actor_id VARCHAR(50) NOT NULL,
    actor_role VARCHAR(20) NOT NULL,
    action VARCHAR(50) NOT NULL,
    resource VARCHAR(100),
    resource_id VARCHAR(100),
    ip_address VARCHAR(45) DEFAULT '127.0.0.1',
    status VARCHAR(20) DEFAULT 'SUCCESS',
    detail JSONB
);

-- 14. Ledger Mutation Change Log
CREATE TABLE IF NOT EXISTS data_change_log (
    change_id BIGSERIAL PRIMARY KEY,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    actor_id VARCHAR(50) NOT NULL,
    table_name VARCHAR(50) NOT NULL,
    record_id VARCHAR(50) NOT NULL,
    action_type VARCHAR(20) NOT NULL,
    old_values JSONB,
    new_values JSONB,
    change_reason TEXT
);

-- 15. AI & LLM Call Telemetry Log (Feature F7 Ops Dashboard)
CREATE TABLE IF NOT EXISTS ai_call_log (
    call_id BIGSERIAL PRIMARY KEY,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    actor_id VARCHAR(50),
    task_type VARCHAR(50) NOT NULL,
    model_id VARCHAR(100) NOT NULL,
    prompt_summary TEXT,
    input_tokens INT DEFAULT 0,
    output_tokens INT DEFAULT 0,
    latency_ms INT DEFAULT 0,
    status VARCHAR(32) DEFAULT 'SUCCESS'
);

-- 16. Question-Level IA Marks & Weak Topic Tracking
CREATE TABLE IF NOT EXISTS ia_question_scores (
    score_id VARCHAR(50) PRIMARY KEY,
    student_srn VARCHAR(32) NOT NULL,
    course_id VARCHAR(32) NOT NULL,
    ia_number INT NOT NULL,
    question_no VARCHAR(16) NOT NULL,
    topic_id VARCHAR(64) NOT NULL,
    topic_title VARCHAR(255) NOT NULL,
    marks_obtained NUMERIC(5,2) NOT NULL,
    max_marks NUMERIC(5,2) NOT NULL,
    score_percentage NUMERIC(5,2) NOT NULL,
    is_weak BOOLEAN NOT NULL DEFAULT FALSE,
    evaluated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- 17. RAG-Generated Weak-Topic Remedial Study Plans
CREATE TABLE IF NOT EXISTS student_study_plans (
    plan_id VARCHAR(50) PRIMARY KEY,
    student_srn VARCHAR(32) NOT NULL,
    course_id VARCHAR(32) NOT NULL,
    weak_topics JSONB NOT NULL,
    retrieved_syllabus_citations JSONB NOT NULL,
    study_plan_text TEXT NOT NULL,
    tasks JSONB,
    generated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    status VARCHAR(20) DEFAULT 'ACTIVE'
);

-- 18. Faculty Assignments & Rubrics
CREATE TABLE IF NOT EXISTS assignments (
    assignment_id VARCHAR(64) PRIMARY KEY,
    course_id VARCHAR(32) NOT NULL,
    faculty_id VARCHAR(32) NOT NULL,
    title TEXT NOT NULL,
    description TEXT,
    problem_statement TEXT,
    max_marks FLOAT DEFAULT 10.0,
    due_date VARCHAR(64),
    rubric JSONB,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- 19. Student Assignment Submissions & Vision Grading
CREATE TABLE IF NOT EXISTS student_assignments (
    id SERIAL PRIMARY KEY,
    assignment_id VARCHAR(64) REFERENCES assignments(assignment_id) ON DELETE CASCADE,
    student_srn VARCHAR(32) NOT NULL,
    status VARCHAR(32) DEFAULT 'ASSIGNED',
    submission_text TEXT,
    marks_obtained FLOAT,
    feedback TEXT,
    submitted_at TIMESTAMPTZ,
    graded_at TIMESTAMPTZ
);

-- 20. Autonomous ReAct Agent Execution Jobs
CREATE TABLE IF NOT EXISTS agent_execution_jobs (
    job_id VARCHAR(64) PRIMARY KEY,
    faculty_id VARCHAR(32) NOT NULL,
    course_id VARCHAR(32) NOT NULL,
    original_filename TEXT NOT NULL,
    detected_type VARCHAR(64),
    status VARCHAR(32) DEFAULT 'PROCESSING',
    steps_log JSONB DEFAULT '[]'::jsonb,
    result_summary JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMPTZ
);

-- 21. Session Attendance Event Logs
CREATE TABLE IF NOT EXISTS student_attendance_logs (
    id SERIAL PRIMARY KEY,
    student_srn VARCHAR(32) NOT NULL,
    course_id VARCHAR(32) NOT NULL,
    session_date VARCHAR(32) NOT NULL,
    status VARCHAR(16) DEFAULT 'PRESENT',
    recorded_by VARCHAR(32),
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- 22. OmniAssistant Persistent Chat Memory
CREATE TABLE IF NOT EXISTS student_chat_messages (
    message_id VARCHAR(64) PRIMARY KEY,
    student_srn VARCHAR(32) NOT NULL,
    course_id VARCHAR(32) DEFAULT 'AIML-401',
    role VARCHAR(20) NOT NULL,
    content TEXT NOT NULL,
    message_type VARCHAR(32) DEFAULT 'GENERAL',
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- Supporting Lookup Indexes
CREATE INDEX IF NOT EXISTS idx_enrollments_srn_course ON course_enrollments(srn, course_id);
CREATE INDEX IF NOT EXISTS idx_ia_scores_srn_course ON ia_question_scores(student_srn, course_id);
CREATE INDEX IF NOT EXISTS idx_materials_course ON learning_materials(course_id);
CREATE INDEX IF NOT EXISTS idx_chat_srn_course ON student_chat_messages(student_srn, course_id);
CREATE INDEX IF NOT EXISTS idx_ai_call_log_created ON ai_call_log(created_at DESC);
