-- =============================================================================
-- Seed Faculty, Students, Platform Users (SYNTHETIC DEMO ACCOUNTS), Marks & Logs
-- =============================================================================
-- Demo account credentials (SYNTHETIC_DEMO_ONLY):
--   Students / Faculty password: password123
--   Admin password:              admin123
-- =============================================================================

INSERT INTO faculty (faculty_id, department_id, department, name, email, designation, phone, specialization)
VALUES
    ('FAC_AIML_01', 'DEPT_CIT', 'School of CIT', 'Dr. Ramesh Kumar', 'ramesh.kumar@reva.edu.in', 'Professor & HoD', '+91 98450 11223', 'Machine Learning & Deep Neural Networks'),
    ('FAC_AIML_02', 'DEPT_CIT', 'School of CIT', 'Prof. Ananya Sharma', 'ananya.s@reva.edu.in', 'Associate Professor', '+91 98450 22334', 'Natural Language Processing & RAG'),
    ('FAC_AIML_03', 'DEPT_CIT', 'School of CIT', 'Dr. Rajesh V', 'rajesh.v@reva.edu.in', 'Senior Advisor & Mentor', '+91 98450 33445', 'Educational Data Mining & XAI')
ON CONFLICT (faculty_id) DO UPDATE SET
    department_id = EXCLUDED.department_id,
    department = EXCLUDED.department,
    name = EXCLUDED.name,
    designation = EXCLUDED.designation;

INSERT INTO students (srn, student_name, email, department_id, program, semester, section, assigned_advisor_id, risk_level, dropout_probability, curricular_units_approved, attendance_rate)
VALUES
    ('R24EA807', 'Sumith U', 'sumith.u@reva.edu.in', 'DEPT_CIT', 'B.Tech in CSE (AI & ML)', 7, 'B', 'FAC_AIML_01', 'LOW', 0.042, 12, 94.5),
    ('R24EA801', 'Aarav Sharma', 'aarav.s@reva.edu.in', 'DEPT_CIT', 'B.Tech in CSE (AI & ML)', 7, 'B', 'FAC_AIML_02', 'LOW', 0.081, 11, 91.0),
    ('R24EA842', 'Priya Nair', 'priya.n@reva.edu.in', 'DEPT_CIT', 'B.Tech in CSE (AI & ML)', 7, 'B', 'FAC_AIML_02', 'MEDIUM', 0.425, 7, 72.0),
    ('R24EA818', 'Vikram Patel', 'vikram.p@reva.edu.in', 'DEPT_CIT', 'B.Tech in CSE (AI & ML)', 7, 'B', 'FAC_AIML_03', 'HIGH', 0.785, 2, 58.5),
    ('R24EA895', 'Sneha Patel', 'sneha.p@reva.edu.in', 'DEPT_CIT', 'B.Tech in CSE (AI & ML)', 7, 'B', 'FAC_AIML_03', 'HIGH', 0.842, 1, 51.0)
ON CONFLICT (srn) DO UPDATE SET
    student_name = EXCLUDED.student_name,
    risk_level = EXCLUDED.risk_level,
    dropout_probability = EXCLUDED.dropout_probability,
    curricular_units_approved = EXCLUDED.curricular_units_approved,
    attendance_rate = EXCLUDED.attendance_rate;

INSERT INTO platform_users (user_id, email, hashed_password, role, entity_id, display_name, department, is_active)
VALUES
    ('USR_807', 'sumith.u@reva.edu.in', '$2b$12$g42L96kTGYDdAeG2ZVRWoOrWFUBZIQJS4ToExvXE.xBI8lIcfQQza', 'student', 'R24EA807', 'Sumith U (Synthetic Demo)', 'AI & ML', TRUE),
    ('USR_801', 'aarav.s@reva.edu.in', '$2b$12$g42L96kTGYDdAeG2ZVRWoOrWFUBZIQJS4ToExvXE.xBI8lIcfQQza', 'student', 'R24EA801', 'Aarav Sharma (Synthetic Demo)', 'AI & ML', TRUE),
    ('USR_842', 'priya.n@reva.edu.in', '$2b$12$g42L96kTGYDdAeG2ZVRWoOrWFUBZIQJS4ToExvXE.xBI8lIcfQQza', 'student', 'R24EA842', 'Priya Nair (Synthetic Demo)', 'AI & ML', TRUE),
    ('USR_818', 'vikram.p@reva.edu.in', '$2b$12$g42L96kTGYDdAeG2ZVRWoOrWFUBZIQJS4ToExvXE.xBI8lIcfQQza', 'student', 'R24EA818', 'Vikram Patel (Synthetic Demo)', 'AI & ML', TRUE),
    ('USR_895', 'sneha.p@reva.edu.in', '$2b$12$g42L96kTGYDdAeG2ZVRWoOrWFUBZIQJS4ToExvXE.xBI8lIcfQQza', 'student', 'R24EA895', 'Sneha Patel (Synthetic Demo)', 'AI & ML', TRUE),
    ('USR_FAC01', 'ramesh.kumar@reva.edu.in', '$2b$12$g42L96kTGYDdAeG2ZVRWoOrWFUBZIQJS4ToExvXE.xBI8lIcfQQza', 'faculty', 'FAC_AIML_01', 'Dr. Ramesh Kumar', 'AI & ML', TRUE),
    ('USR_FAC02', 'ananya.s@reva.edu.in', '$2b$12$g42L96kTGYDdAeG2ZVRWoOrWFUBZIQJS4ToExvXE.xBI8lIcfQQza', 'faculty', 'FAC_AIML_02', 'Prof. Ananya Sharma', 'AI & ML', TRUE),
    ('USR_FAC03', 'rajesh.v@reva.edu.in', '$2b$12$g42L96kTGYDdAeG2ZVRWoOrWFUBZIQJS4ToExvXE.xBI8lIcfQQza', 'faculty', 'FAC_AIML_03', 'Dr. Rajesh V', 'AI & ML', TRUE),
    ('USR_ADMIN', 'admin@reva.edu.in', '$2b$12$09G/SPVcAD0J5TG9WvrWf.N7YD0mtKAmky/uwJ0vsmysCpn6KnHh.', 'admin', 'ADMIN_REVA', 'Campus Administrator', 'Administration', TRUE)
ON CONFLICT (user_id) DO UPDATE SET
    email = EXCLUDED.email,
    hashed_password = EXCLUDED.hashed_password,
    role = EXCLUDED.role,
    entity_id = EXCLUDED.entity_id,
    display_name = EXCLUDED.display_name,
    is_active = TRUE;

INSERT INTO course_enrollments (srn, course_id, semester, ia1_score, ia2_score, assignment_score, exam_score, attendance_pct, overall_grade)
VALUES
    ('R24EA807', 'AIML-401', 7, 28.5, 29.0, 9.5, 92.0, 95.0, 'A+'),
    ('R24EA801', 'AIML-401', 7, 26.0, 27.5, 9.0, 86.0, 91.0, 'A'),
    ('R24EA842', 'AIML-401', 7, 19.0, 21.0, 7.5, 71.0, 72.0, 'B'),
    ('R24EA818', 'AIML-401', 7, 12.0, 14.5, 5.0, 52.0, 58.5, 'C'),
    ('R24EA895', 'AIML-401', 7, 9.0, 11.0, 4.0, 44.0, 51.0, 'D')
ON CONFLICT (srn, course_id, semester) DO UPDATE SET
    ia1_score = EXCLUDED.ia1_score,
    ia2_score = EXCLUDED.ia2_score,
    assignment_score = EXCLUDED.assignment_score,
    exam_score = EXCLUDED.exam_score,
    attendance_pct = EXCLUDED.attendance_pct;

INSERT INTO ia_question_scores (score_id, student_srn, course_id, ia_number, question_no, topic_id, topic_title, marks_obtained, max_marks, score_percentage, is_weak)
VALUES
    ('IA_807_Q1', 'R24EA807', 'AIML-401', 1, 'Q1', 'MATH_PARTIAL_DERIV', 'Multivariable Calculus: Partial Derivatives', 9.5, 10.0, 95.0, FALSE),
    ('IA_807_Q2', 'R24EA807', 'AIML-401', 1, 'Q2', 'MATH_CHAIN_RULE', 'Multivariate Chain Rule & Graph Propagation', 10.0, 10.0, 100.0, FALSE),
    ('IA_807_Q3', 'R24EA807', 'AIML-401', 1, 'Q3', 'DL_BACKPROP', 'Reverse-Mode Autodiff & Backpropagation', 10.0, 10.0, 100.0, FALSE),
    ('IA_818_Q1', 'R24EA818', 'AIML-401', 1, 'Q1', 'MATH_PARTIAL_DERIV', 'Multivariable Calculus: Partial Derivatives', 4.0, 10.0, 40.0, TRUE),
    ('IA_818_Q2', 'R24EA818', 'AIML-401', 1, 'Q2', 'MATH_CHAIN_RULE', 'Multivariate Chain Rule & Graph Propagation', 3.0, 10.0, 30.0, TRUE),
    ('IA_818_Q3', 'R24EA818', 'AIML-401', 1, 'Q3', 'DL_BACKPROP', 'Reverse-Mode Autodiff & Backpropagation', 3.5, 10.0, 35.0, TRUE),
    ('IA_842_Q1', 'R24EA842', 'AIML-401', 1, 'Q1', 'MATH_PARTIAL_DERIV', 'Multivariable Calculus: Partial Derivatives', 8.0, 10.0, 80.0, FALSE),
    ('IA_842_Q2', 'R24EA842', 'AIML-401', 1, 'Q2', 'MATH_CHAIN_RULE', 'Multivariate Chain Rule & Graph Propagation', 6.5, 10.0, 65.0, FALSE),
    ('IA_842_Q3', 'R24EA842', 'AIML-401', 1, 'Q3', 'DL_BACKPROP', 'Reverse-Mode Autodiff & Backpropagation', 4.5, 10.0, 45.0, TRUE)
ON CONFLICT (score_id) DO UPDATE SET
    marks_obtained = EXCLUDED.marks_obtained,
    score_percentage = EXCLUDED.score_percentage,
    is_weak = EXCLUDED.is_weak;

INSERT INTO assignments (assignment_id, course_id, faculty_id, title, description, problem_statement, max_marks, due_date, rubric)
VALUES
    (
        'ASG_AIML401_01',
        'AIML-401',
        'FAC_AIML_01',
        'Backpropagation & Chain Rule Derivation',
        'Derive step-by-step partial gradients across a 2-layer MLP.',
        'Compute dL/dW1 and dL/dW2 explicitly using the multivariate chain rule for cross-entropy loss.',
        10.0,
        '2026-12-15',
        '[{"criterion": "Chain Rule Formulation", "max_points": 5.0}, {"criterion": "Numerical Verification & Clarity", "max_points": 5.0}]'::jsonb
    )
ON CONFLICT (assignment_id) DO NOTHING;

INSERT INTO student_assignments (id, assignment_id, student_srn, status)
VALUES
    (1, 'ASG_AIML401_01', 'R24EA807', 'ASSIGNED'),
    (2, 'ASG_AIML401_01', 'R24EA818', 'ASSIGNED'),
    (3, 'ASG_AIML401_01', 'R24EA842', 'ASSIGNED')
ON CONFLICT (id) DO NOTHING;

INSERT INTO faculty_interventions (intervention_id, srn, faculty_id, course_id, intervention_type, action_notes, status)
VALUES
    (1, 'R24EA818', 'FAC_AIML_03', 'AIML-401', 'PACD-RAG Calculus Remediation', '[SYNTHETIC_DEMO_ONLY] Assigned Partial Derivatives and Chain Rule remedial drills.', 'In-Progress'),
    (2, 'R24EA895', 'FAC_AIML_03', 'AIML-401', 'Attendance & Mentor Outreach', '[SYNTHETIC_DEMO_ONLY] Scheduled faculty advisor counseling session for low attendance.', 'Open')
ON CONFLICT (intervention_id) DO NOTHING;

INSERT INTO academic_advising_logs (log_id, srn, faculty_id, intervention_type, notes, status)
VALUES
    (1, 'R24EA818', 'FAC_AIML_03', 'Prerequisite Remediation', '[SYNTHETIC_DEMO_ONLY] Struggling with multivariable calculus; assigned DAG micro-drills.', 'In-Progress'),
    (2, 'R24EA895', 'FAC_AIML_03', 'Attendance Advisory', '[SYNTHETIC_DEMO_ONLY] Counseling session scheduled regarding missed lab sessions.', 'Open')
ON CONFLICT (log_id) DO NOTHING;

INSERT INTO ai_call_log (call_id, actor_id, task_type, model_id, prompt_summary, input_tokens, output_tokens, latency_ms, status)
VALUES
    (1, 'USR_807', 'RAG_SYLLABUS', 'us.anthropic.claude-sonnet-4-5-20250929-v1:0', '[PII_MASKED] Explain backpropagation chain rule prerequisites', 420, 280, 610, 'SUCCESS'),
    (2, 'USR_818', 'WEAK_TOPIC_PLAN', 'flux-flash', '[PII_MASKED] Generate 5-day partial derivatives study schedule', 350, 220, 240, 'FALLBACK_SUCCESS'),
    (3, 'USR_842', 'RAG_GUARD', 'local_deterministic', '[PII_MASKED] Grounding verification check below tau_faith=0.65', 0, 0, 28, 'REJECT_OR_REGENERATE')
ON CONFLICT (call_id) DO NOTHING;

SELECT setval(pg_get_serial_sequence('student_assignments', 'id'), COALESCE((SELECT MAX(id) FROM student_assignments), 1));
SELECT setval(pg_get_serial_sequence('faculty_interventions', 'intervention_id'), COALESCE((SELECT MAX(intervention_id) FROM faculty_interventions), 1));
SELECT setval(pg_get_serial_sequence('academic_advising_logs', 'log_id'), COALESCE((SELECT MAX(log_id) FROM academic_advising_logs), 1));
SELECT setval(pg_get_serial_sequence('ai_call_log', 'call_id'), COALESCE((SELECT MAX(call_id) FROM ai_call_log), 1));

INSERT INTO learning_materials (material_id, course_id, unit_name, concept_id, material_type, title, content_text, file_name, uploaded_by_faculty_id)
VALUES
    ('AIML-401_MATH_LIN_ALG_Unit-01-Slide-03', 'AIML-401', 'Unit 1: Mathematical Foundations & Optimization', 'MATH_LIN_ALG', 'lecture_notes', 'Linear Algebra & Vector Spaces', 'Course: AIML-401 | Unit: Unit 1: Mathematical Foundations & Optimization | Slide: Unit-01-Slide-03
Concept: Linear Algebra & Vector Spaces (MATH_LIN_ALG) [Bloom''s Level: Understand, Tier: Foundational]

1. Overview & Pedagogical Definition:
Foundational vector spaces, linear combinations, basis vectors, and coordinate transformations essential for high-dimensional data representation.

2. Core Mathematical Formulation & Governing Equations:
Key Formula: V = \text{span}\{v_1, v_2, \dots, v_n\}, \quad \sum_{i=1}^n c_i v_i = 0 \implies c_i = 0

3. Essential Learning Competencies:
By mastering this topic, students can: Understand vector space axioms and linear independence; Perform basis transformations and coordinate changes; Formulate engineering problems in matrix-vector notation.

4. Diagnostic Notes & Common Misconceptions:
Students often score low on Linear Algebra & Vector Spaces when they fail to grasp its upstream prerequisite dependencies. Analytical problem solving requires setting up the algebraic parameters correctly and validating boundary conditions. Estimated study duration for comprehensive remediation: 60 minutes.

5. Application in ML & AI Systems:
Linear Algebra & Vector Spaces directly supports downstream tasks including gradient optimization, loss minimization, neural network backpropagation, and transparent model diagnostics.', 'aiml-401_math_lin_alg_unit-01-slide-03.pdf', 'FAC_AIML_01'),
    ('AIML-401_MATH_DERIV_Unit-01-Slide-40', 'AIML-401', 'Unit 1: Mathematical Foundations & Optimization', 'MATH_DERIV', 'lecture_notes', 'Partial Derivatives & Multivariable Gradients', 'Course: AIML-401 | Unit: Unit 1: Mathematical Foundations & Optimization | Slide: Unit-01-Slide-40
Concept: Partial Derivatives & Multivariable Gradients (MATH_DERIV) [Bloom''s Level: Understand, Tier: Foundational]

1. Overview & Pedagogical Definition:
Multivariable differential calculus, partial derivatives, and gradient vectors defining the local slope of multi-dimensional loss surfaces.

2. Core Mathematical Formulation & Governing Equations:
Key Formula: \nabla f(x) = \left[ \frac{\partial f}{\partial x_1}, \frac{\partial f}{\partial x_2}, \dots, \frac{\partial f}{\partial x_d} \right]^T

3. Essential Learning Competencies:
By mastering this topic, students can: Compute first-order partial derivatives of multivariable scalar functions; Assemble partial derivatives into the gradient vector nabla f(x); Interpret the gradient as the direction of steepest ascent.

4. Diagnostic Notes & Common Misconceptions:
Students often score low on Partial Derivatives & Multivariable Gradients when they fail to grasp its upstream prerequisite dependencies. Analytical problem solving requires setting up the algebraic parameters correctly and validating boundary conditions. Estimated study duration for comprehensive remediation: 55 minutes.

5. Application in ML & AI Systems:
Partial Derivatives & Multivariable Gradients directly supports downstream tasks including gradient optimization, loss minimization, neural network backpropagation, and transparent model diagnostics.', 'aiml-401_math_deriv_unit-01-slide-40.pdf', 'FAC_AIML_01'),
    ('AIML-401_MATH_CHAIN_RULE_Unit-01-Slide-45', 'AIML-401', 'Unit 1: Mathematical Foundations & Optimization', 'MATH_CHAIN_RULE', 'lecture_notes', 'Multivariable Calculus Chain Rule', 'Course: AIML-401 | Unit: Unit 1: Mathematical Foundations & Optimization | Slide: Unit-01-Slide-45
Concept: Multivariable Calculus Chain Rule (MATH_CHAIN_RULE) [Bloom''s Level: Apply, Tier: Foundational]

1. Overview & Pedagogical Definition:
Calculus principle for computing the derivative of composite multivariable functions, forming the mathematical backbone of backpropagation.

2. Core Mathematical Formulation & Governing Equations:
Key Formula: \frac{df}{dt} = \sum_{i=1}^n \frac{\partial f}{\partial u_i} \frac{\partial u_i}{\partial t}, \quad \frac{\partial L}{\partial w_j} = \frac{\partial L}{\partial \hat{y}} \frac{\partial \hat{y}}{\partial z} \frac{\partial z}{\partial w_j}

3. Essential Learning Competencies:
By mastering this topic, students can: Apply chain rule to composite functions f(g(x)); Trace derivative propagation along intermediate computational paths; Derive gradient formulas for nested scalar-vector functions.

4. Diagnostic Notes & Common Misconceptions:
Students often score low on Multivariable Calculus Chain Rule when they fail to grasp its upstream prerequisite dependencies. Analytical problem solving requires setting up the algebraic parameters correctly and validating boundary conditions. Estimated study duration for comprehensive remediation: 60 minutes.

5. Application in ML & AI Systems:
Multivariable Calculus Chain Rule directly supports downstream tasks including gradient optimization, loss minimization, neural network backpropagation, and transparent model diagnostics.', 'aiml-401_math_chain_rule_unit-01-slide-45.pdf', 'FAC_AIML_01'),
    ('AIML-401_MATH_GRAD_DESC_Unit-01-Slide-65', 'AIML-401', 'Unit 1: Mathematical Foundations & Optimization', 'MATH_GRAD_DESC', 'lecture_notes', 'Gradient Descent Optimization', 'Course: AIML-401 | Unit: Unit 1: Mathematical Foundations & Optimization | Slide: Unit-01-Slide-65
Concept: Gradient Descent Optimization (MATH_GRAD_DESC) [Bloom''s Level: Apply, Tier: Intermediate]

1. Overview & Pedagogical Definition:
Iterative optimization stepping parameters in the negative gradient direction to find stationary points of loss surfaces.

2. Core Mathematical Formulation & Governing Equations:
Key Formula: \theta^{(t+1)} = \theta^{(t)} - \alpha \nabla_{\theta} J(\theta^{(t)})

3. Essential Learning Competencies:
By mastering this topic, students can: Formulate the gradient descent weight update rule; Analyze the impact of learning rate alpha on convergence vs divergence; Implement batch gradient descent on continuous loss functions.

4. Diagnostic Notes & Common Misconceptions:
Students often score low on Gradient Descent Optimization when they fail to grasp its upstream prerequisite dependencies. Analytical problem solving requires setting up the algebraic parameters correctly and validating boundary conditions. Estimated study duration for comprehensive remediation: 60 minutes.

5. Application in ML & AI Systems:
Gradient Descent Optimization directly supports downstream tasks including gradient optimization, loss minimization, neural network backpropagation, and transparent model diagnostics.', 'aiml-401_math_grad_desc_unit-01-slide-65.pdf', 'FAC_AIML_01'),
    ('AIML-401_DL_BACKPROP_Unit-03-Slide-32', 'AIML-401', 'Unit 3: Deep Neural Architectures', 'DL_BACKPROP', 'lecture_notes', 'Backpropagation Algorithm & Reverse-Mode Autodiff', 'Course: AIML-401 | Unit: Unit 3: Deep Neural Architectures | Slide: Unit-03-Slide-32
Concept: Backpropagation Algorithm & Reverse-Mode Autodiff (DL_BACKPROP) [Bloom''s Level: Analyze, Tier: Advanced]

1. Overview & Pedagogical Definition:
Core algorithm recursively applying multivariable calculus chain rules across hidden layers to compute exact parameter gradients for network optimization.

2. Core Mathematical Formulation & Governing Equations:
Key Formula: \delta^{[l]} = \left( (W^{[l+1]})^T \delta^{[l+1]} \right) \odot g''^{[l]}(z^{[l]}), \quad \frac{\partial L}{\partial W^{[l]}} = \delta^{[l]} (a^{[l-1]})^T, \quad \frac{\partial L}{\partial b^{[l]}} = \delta^{[l]}

3. Essential Learning Competencies:
By mastering this topic, students can: Derive error delta vectors delta^[l] = (W^[l+1]T delta^[l+1]) * g''^[l](z^[l]); Compute weight gradient matrices dL/dW^[l] = delta^[l] (a^[l-1])^T; Implement end-to-end backpropagation from scratch in vectorized Python/NumPy.

4. Diagnostic Notes & Common Misconceptions:
Students often score low on Backpropagation Algorithm & Reverse-Mode Autodiff when they fail to grasp its upstream prerequisite dependencies. Analytical problem solving requires setting up the algebraic parameters correctly and validating boundary conditions. Estimated study duration for comprehensive remediation: 75 minutes.

5. Application in ML & AI Systems:
Backpropagation Algorithm & Reverse-Mode Autodiff directly supports downstream tasks including gradient optimization, loss minimization, neural network backpropagation, and transparent model diagnostics.', 'aiml-401_dl_backprop_unit-03-slide-32.pdf', 'FAC_AIML_01'),
    ('AIML-401_XAI_SHAP_Unit-04-Slide-24', 'AIML-401', 'Unit 4: Explainable AI & Diagnostic Calibration', 'XAI_SHAP', 'lecture_notes', 'Shapley Additive Explanations (SHAP)', 'Course: AIML-401 | Unit: Unit 4: Explainable AI & Diagnostic Calibration | Slide: Unit-04-Slide-24
Concept: Shapley Additive Explanations (SHAP) (XAI_SHAP) [Bloom''s Level: Analyze, Tier: Advanced]

1. Overview & Pedagogical Definition:
Unified framework connecting cooperative game theory to additive feature attribution, delivering provably fair local and global explanations.

2. Core Mathematical Formulation & Governing Equations:
Key Formula: f(x) = \phi_0 + \sum_{i=1}^M \phi_i(x), \quad \phi_i(x) = \text{attribution of feature } i

3. Essential Learning Competencies:
By mastering this topic, students can: Formulate local additive feature attribution f(x) = phi_0 + sum phi_i; Interpret SHAP waterfall plots, force plots, and summary beeswarm plots; Compute baseline expected value phi_0 = E[f(x)].

4. Diagnostic Notes & Common Misconceptions:
Students often score low on Shapley Additive Explanations (SHAP) when they fail to grasp its upstream prerequisite dependencies. Analytical problem solving requires setting up the algebraic parameters correctly and validating boundary conditions. Estimated study duration for comprehensive remediation: 70 minutes.

5. Application in ML & AI Systems:
Shapley Additive Explanations (SHAP) directly supports downstream tasks including gradient optimization, loss minimization, neural network backpropagation, and transparent model diagnostics.', 'aiml-401_xai_shap_unit-04-slide-24.pdf', 'FAC_AIML_01'),
    ('AIML-401_OKF_CONCEPT_DAG_Unit-04-Slide-72', 'AIML-401', 'Unit 4: Explainable AI & Diagnostic Calibration', 'OKF_CONCEPT_DAG', 'lecture_notes', 'Ontological Prerequisite DAG Representation', 'Course: AIML-401 | Unit: Unit 4: Explainable AI & Diagnostic Calibration | Slide: Unit-04-Slide-72
Concept: Ontological Prerequisite DAG Representation (OKF_CONCEPT_DAG) [Bloom''s Level: Analyze, Tier: Advanced]

1. Overview & Pedagogical Definition:
Formal ontological curriculum representation enforcing strict prerequisite dependencies and guaranteeing pedagogically valid learning progressions.

2. Core Mathematical Formulation & Governing Equations:
Key Formula: G = (V, E), \quad e_{ij} = (v_i \to v_j) \implies \text{Mastery}(v_i) \prec \text{Study}(v_j), \quad \text{Cycles}(G) = \emptyset

3. Essential Learning Competencies:
By mastering this topic, students can: Formulate curriculum concepts and prerequisite constraints as a directed acyclic graph G = (V, E); Verify DAG acyclicity using Kahn''s algorithm and Tarjan''s strongly connected components; Compute topological learning sequences consistent with prerequisite requirements.

4. Diagnostic Notes & Common Misconceptions:
Students often score low on Ontological Prerequisite DAG Representation when they fail to grasp its upstream prerequisite dependencies. Analytical problem solving requires setting up the algebraic parameters correctly and validating boundary conditions. Estimated study duration for comprehensive remediation: 70 minutes.

5. Application in ML & AI Systems:
Ontological Prerequisite DAG Representation directly supports downstream tasks including gradient optimization, loss minimization, neural network backpropagation, and transparent model diagnostics.', 'aiml-401_okf_concept_dag_unit-04-slide-72.pdf', 'FAC_AIML_01')
ON CONFLICT (material_id) DO NOTHING;
