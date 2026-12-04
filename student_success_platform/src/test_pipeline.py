import sys
sys.path.insert(0, "student_success_platform/src")
from automated_pipeline import AutomatedPipelineManager, BatchIAIngestRequest, StudentBatchItem, QuestionScoreItem

mgr = AutomatedPipelineManager()
payload = BatchIAIngestRequest(
    batch_id="TEST_BATCH_AUTO_001",
    course_id="AIML-401",
    semester=7,
    ia_number=1,
    faculty_id="FAC_AIML_01",
    records=[
        StudentBatchItem(
            srn="R24EA818",
            attendance_pct=64.0,  # Below 75% -> shortage
            questions=[
                QuestionScoreItem(question_no="Q1", topic_id="MATH_CHAIN_RULE", topic_title="Chain Rule & Gradients", marks_obtained=3.0, max_marks=10.0), # 30% -> weak
                QuestionScoreItem(question_no="Q2", topic_id="DL_BACKPROP", topic_title="Backpropagation Algorithms", marks_obtained=3.5, max_marks=10.0),    # 35% -> weak
                QuestionScoreItem(question_no="Q3", topic_id="DL_NN_TRAIN", topic_title="Deep Neural Network Training", marks_obtained=8.0, max_marks=10.0)    # 80% -> strong
            ]
        )
    ]
)

print("Executing automated batch pipeline...")
res = mgr.execute_batch_ia_pipeline(payload)
print("Pipeline Status:", res.get("status"))
print("Summary:", res.get("pipeline_summary"))

