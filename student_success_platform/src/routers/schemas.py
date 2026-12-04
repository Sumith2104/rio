"""
Pydantic Request/Response DTOs shared across PACD-RAG routers.
"""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    identifier: str = Field(..., example="sumithu.dev@gmail.com", description="Email, SRN, or Faculty ID")
    password: str = Field(..., example="password123")
    role: Optional[str] = Field(None, example="student", description="Optional role filter ('student' or 'faculty')")


class SendOtpRequest(BaseModel):
    identifier: str = Field(..., example="sumith.u@reva.edu.in", description="Email, SRN, or Faculty ID")
    role: str = Field("student", example="student", description="'student' or 'faculty'")


class VerifyOtpRequest(BaseModel):
    identifier: str = Field(..., example="sumith.u@reva.edu.in", description="Email, SRN, or Faculty ID")
    otp: str = Field(..., example="123456", description="6-digit verification code")


class RefreshTokenRequest(BaseModel):
    refresh_token: str = Field(..., description="Valid refresh JWT returned by login or verify-otp")


class PrivacyConsentRequest(BaseModel):
    ai_tutor_consent: bool = Field(True, description="Allow anonymized/PII-masked academic context to be sent to external LLM APIs")
    analytics_consent: bool = Field(True, description="Allow early-warning predictive analytics on academic records")


class StreamingRAGRequest(BaseModel):
    query: str = Field(..., example="Explain the multivariate chain rule for neural backpropagation")
    target_concept_id: Optional[str] = Field(None, example="MATH_CHAIN_RULE")


class RAGQueryRequest(BaseModel):
    query: str = Field(..., example="Why is the chain rule needed in backpropagation?")
    target_concept_id: Optional[str] = Field(None, example="DL_BACKPROP")


class SubmitDrillRequest(BaseModel):
    concept_id: str = Field(..., example="MATH_CHAIN_RULE")
    selected_option_index: int = Field(..., example=1)
    correct_option_index: int = Field(..., example=1)


class DiCEPlanDispatchRequest(BaseModel):
    student_srn: str = "R24EA895"
    course_id: Optional[str] = "AIML-401 Deep Learning"
    advice: Optional[str] = None
    weak_topics: Optional[List[str]] = None
    targets: Optional[str] = None
    projected_pass_prob: Optional[float] = None


class NotificationDispatchRequest(BaseModel):
    notification_type: str = Field("doc_upload", example="doc_upload")
    student_srn: str = Field("STU-807", example="STU-807")
    course_id: Optional[str] = Field("AIML-401", example="AIML-401")
    title: Optional[str] = Field("Course Material / Assignment / Attendance Alert", example="Convolutional Neural Networks & Backprop")
    unit_name: Optional[str] = Field("Unit 3: Deep Neural Networks", example="Unit 3: Deep Neural Networks")
    uploaded_by: Optional[str] = Field("Dr. Ramesh Kumar", example="Dr. Ramesh Kumar")
    due_date: Optional[str] = Field("2026-11-10", example="2026-11-10")
    marks: Optional[str] = Field("10 Marks", example="10 Marks")
    attendance_rate: Optional[str] = Field("68.0%", example="68.0%")
    threshold: Optional[str] = Field("75.0%", example="75.0%")


class MaterialUploadRequest(BaseModel):
    title: str = Field(..., example="Lecture 4: Backpropagation Gradients")
    content_text: str = Field(..., example="Detailed lecture text explaining chain rule and gradient descent.")
    material_type: str = Field("lecture_notes", example="lecture_notes")
    unit_name: str = Field("Unit 3: Deep Neural Networks", example="Unit 3: Deep Neural Networks")
    concept_id: Optional[str] = Field(None, example="DL_BACKPROP")
    file_name: Optional[str] = Field(None, example="lecture_4.pdf")
    uploaded_by_faculty_id: Optional[str] = Field(None, example="FAC_AIML_01")


class UpdateMaterialRequest(BaseModel):
    title: Optional[str] = None
    unit_name: Optional[str] = None
    concept_id: Optional[str] = None


class CreateAssessmentScoreRequest(BaseModel):
    student_srn: str = Field(..., example="R24EA895")
    ia_number: int = Field(..., example=1)
    question_no: str = Field(..., example="Q1")
    topic_id: str = Field(..., example="DL_BACKPROP")
    topic_title: str = Field(..., example="Reverse-Mode Autodiff & Backpropagation")
    marks_obtained: float = Field(..., example=4.5)
    max_marks: float = Field(10.0, example=10.0)


class QPSectionItem(BaseModel):
    question_no: str = Field(..., example="Q1")
    topic_id: str = Field(..., example="MATH_PARTIAL_DERIV")
    topic_title: str = Field(..., example="Multivariable Calculus: Partial Derivatives")
    max_marks: float = Field(10.0, example=10.0)
    concept_description: Optional[str] = Field(None, example="Evaluation of partial derivatives and tangent planes")


class UploadQPRequest(BaseModel):
    ia_number: int = Field(1, ge=1, le=3, example=1)
    title: str = Field(..., example="IA-1 Question Paper & Section Blueprint: Deep Learning")
    unit_name: Optional[str] = Field("Unit 1 & Unit 2: Differential Optimization", example="Unit 1 & Unit 2")
    file_name: Optional[str] = Field("IA1_Question_Paper_CSE4001.pdf", example="IA1_Question_Paper_CSE4001.pdf")
    sections: List[QPSectionItem] = Field(default_factory=list)
    faculty_id: Optional[str] = Field("FAC_AIML_01")


class UpdateAssessmentScoreRequest(BaseModel):
    marks_obtained: Optional[float] = None
    max_marks: Optional[float] = None
    topic_id: Optional[str] = None
    topic_title: Optional[str] = None
    question_no: Optional[str] = None


class CreateStudentRequest(BaseModel):
    srn: str = Field(..., example="R24EA850")
    student_name: str = Field(..., example="Vikram Singhania")
    email: str = Field(..., example="vikram.s@reva.edu.in")
    program: Optional[str] = "B.Tech CSE (AIML)"
    semester: Optional[int] = 5
    section: Optional[str] = "A"
    attendance_rate: float = Field(82.0, example=82.0)
    ia1_score: Optional[float] = Field(22.0, example=22.0)
    ia2_score: Optional[float] = Field(23.5, example=23.5)
    asg1_score: Optional[float] = Field(8.0, example=8.0)
    asg2_score: Optional[float] = Field(8.5, example=8.5)


class UpdateStudentRequest(BaseModel):
    student_name: Optional[str] = None
    email: Optional[str] = None
    attendance_rate: Optional[float] = None
    ia1_score: Optional[float] = None
    ia2_score: Optional[float] = None
    asg1_score: Optional[float] = None
    asg2_score: Optional[float] = None
    overall_grade: Optional[str] = None


class CreateAssignmentRequest(BaseModel):
    course_id: Optional[str] = "AIML-401"
    title: str = Field(..., example="Assignment 4: Generative Adversarial Networks")
    description: Optional[str] = ""
    problem_statement: str = Field(..., example="Implement minimax objective function for WGAN-GP.")
    max_marks: float = Field(10.0, example=10.0)
    due_date: Optional[str] = Field("2026-11-20 23:59", example="2026-11-20 23:59")


class UpdateAssignmentRequest(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    problem_statement: Optional[str] = None
    max_marks: Optional[float] = None
    due_date: Optional[str] = None


class UpdateInterventionRequest(BaseModel):
    intervention_type: Optional[str] = None
    action_notes: Optional[str] = None
    status: Optional[str] = None


class InterventionLogRequest(BaseModel):
    srn: str = Field(..., example="R24EA818")
    faculty_id: str = Field(..., example="FAC_AIML_03")
    course_id: Optional[str] = Field("AIML-401", example="AIML-401")
    intervention_type: str = Field(..., example="PACD-RAG Calculus Remediation")
    action_notes: str = Field(..., example="Assigned adaptive micro-drills on Partial Derivatives.")
    status: str = Field("In-Progress", example="In-Progress")


class InterventionRescoreRequest(BaseModel):
    current_risk_prob: float = Field(..., ge=0.0, le=1.0, example=0.31)
    followup_attendance: Optional[float] = Field(None, ge=0.0, le=100.0, example=79.0)
    notes: Optional[str] = Field("", example="Post-remediation IA-2 re-evaluation after 3 weeks.")


class CounterfactualSimulationRequest(BaseModel):
    attendance: float = Field(75.0, example=75.0, description="Hypothetical attendance percentage")
    ia2_marks: float = Field(18.0, example=18.0, description="Hypothetical IA2 marks")
    ia1_marks: Optional[float] = Field(12.0, example=12.0, description="Current IA1 marks")
    past_sgpa: Optional[float] = Field(6.5, example=6.5, description="Historical SGPA")


class ChatMessageRequest(BaseModel):
    session_id: Optional[str] = Field(None, example="SES_R807_01")
    query: str = Field(..., example="How does Backpropagation calculate derivatives using chain rule?")
    course_id: str = Field("AIML-401", example="AIML-401")


class ColdStartRequest(BaseModel):
    student_srn: str = Field(..., example="R24EA999")
    student_name: str = Field(..., example="Rahul Verma")
    twelfth_marks_pct: float = Field(..., example=62.5)
    entrance_exam_percentile: float = Field(..., example=55.0)
    math_proficiency_score: float = Field(..., example=58.0)
    admission_stream: Optional[str] = Field("CSE (AI & ML)", example="CSE (AI & ML)")


class TrajectoryAnalysisRequest(BaseModel):
    weekly_attendance: List[float] = Field(..., example=[85, 82, 78, 70, 65, 62])
    ia_scores: List[float] = Field(..., example=[15.0, 11.5])
    assignment_delays: Optional[List[float]] = Field(None, example=[0, 1, 2, 3, 4, 4])


class SyllabusExtractRequest(BaseModel):
    syllabus_text: str = Field(..., example="Module 1: Calculus, Differentiation. Module 2: Backpropagation, Loss.")


class LMSEventIngestRequest(BaseModel):
    student_srn: str = Field(..., example="R24EA807")
    event_type: str = Field(..., example="VIDEO_WATCH")
    course_id: str = Field("AIML-401", example="AIML-401")
    metadata: Optional[Dict[str, Any]] = Field(None, example={"duration_minutes": 35, "completion_pct": 88.0})


class StudentAssignmentSubmitRequest(BaseModel):
    submission_text: str = Field(..., example="Derivation of backpropagation error gradients using chain rule...")


class GenerateNotesRequest(BaseModel):
    topic: Optional[str] = "Backpropagation Algorithm & Gradient Flow"
    course_id: Optional[str] = "AIML-401"


class OmniChatRequest(BaseModel):
    query: str = Field(..., example="Will I pass the exam with my current marks?")
    course_id: Optional[str] = Field("AIML-401", example="AIML-401")
    chat_history: Optional[List[Dict[str, Any]]] = Field(None)


class AutoGradeRequest(BaseModel):
    student_srn: str = Field(..., example="R24EA807")


class StreamMarkRequest(BaseModel):
    student_srn: str = Field(..., example="R24EA818")
    course_id: str = Field("AIML-401", example="AIML-401")
    ia_component: str = Field("IA_1", example="IA_1")
    question_id: str = Field("Q2_BACKPROP", example="Q2_BACKPROP")
    marks_obtained: float = Field(..., example=3.5)
    max_marks: float = Field(10.0, example=10.0)
    concept_tag: str = Field("DL_BACKPROP", example="DL_BACKPROP")
    evaluator_id: Optional[str] = Field("USR_FAC01", example="USR_FAC01")


class GradeUpdateRequest(BaseModel):
    srn: Optional[str] = Field(None, example="R24EA818", description="Student Institutional Registration Number")
    student_srn: Optional[str] = Field(None, example="R24EA818", description="Student Institutional Registration Number alias")
    course_id: str = Field(..., example="AIML-401", description="Subject Code")
    semester: int = Field(7, example=7)
    ia1_score: Optional[float] = Field(None, ge=0.0, le=30.0, example=24.5, description="Internal Assessment 1 (out of 30)")
    ia2_score: Optional[float] = Field(None, ge=0.0, le=30.0, example=22.0, description="Internal Assessment 2 (out of 30)")
    assignment_score: Optional[float] = Field(None, ge=0.0, le=10.0, example=8.5, description="Assignment score (out of 10)")
    exam_score: Optional[float] = Field(None, ge=0.0, le=100.0, example=72.0, description="End Semester Exam (out of 100)")
    attendance_pct: Optional[float] = Field(None, ge=0.0, le=100.0, example=82.5, description="Class attendance percentage")
    overall_grade: Optional[str] = Field(None, example="A", description="Letter Grade (A+, A, B, C, D, F)")
