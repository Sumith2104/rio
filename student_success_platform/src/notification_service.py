"""
=============================================================================
REVA SMART CAMPUS PLATFORM - SMTP NOTIFICATION DISPATCHER SERVICE
=============================================================================
Uses native Python `smtplib` (`python_mailer.py`) and parameterized SQL queries
(`flux_db.execute_safe`) — eliminating Node.js subprocess execution and SQL
f-string injection risks.
=============================================================================
"""

import logging
from typing import Dict, Any, Optional, List

from fluxbase_client import FluxbaseClient
from python_mailer import send_email_smtp

logger = logging.getLogger("NotificationService")
logger.setLevel(logging.INFO)


class NotificationService:
    def __init__(self):
        self.flux_db = FluxbaseClient()

    def get_student_contact(self, srn_or_id: str) -> Dict[str, str]:
        """Query student's name and email cleanly using parameterized SQL."""
        clean_id = (srn_or_id or "").strip()
        alias_map = {
            "STU-807": "R24EA807",
            "STU-818": "R24EA818",
            "STU-842": "R24EA842",
            "STU-801": "R24EA801",
            "STU-895": "R24EA895",
        }
        resolved_srn = alias_map.get(clean_id, clean_id)

        try:
            st_res = self.flux_db.execute_safe(
                "SELECT srn, student_name, email FROM students WHERE LOWER(srn) = LOWER(:srn) LIMIT 1;",
                {"srn": resolved_srn},
            )
            st_rows = st_res.get("rows", [])
            if st_rows:
                r = st_rows[0]
                return {
                    "email": r.get("email") or "sumithu.dev@gmail.com",
                    "name": r.get("student_name") or "Student",
                    "entityId": resolved_srn,
                }

            res = self.flux_db.execute_safe(
                """
                SELECT email, display_name, entity_id, role
                FROM platform_users
                WHERE (LOWER(entity_id) = LOWER(:srn) OR LOWER(user_id) = LOWER(:cid) OR LOWER(email) = LOWER(:cid))
                  AND role = 'student'
                LIMIT 1;
                """,
                {"srn": resolved_srn, "cid": clean_id},
            )
            rows = res.get("rows", [])
            if rows:
                row = rows[0]
                return {
                    "email": row.get("email") or "sumithu.dev@gmail.com",
                    "name": row.get("display_name") or "Student",
                    "entityId": row.get("entity_id") or resolved_srn,
                }
        except Exception as e:
            logger.warning(f"Error querying student contact: {e}")

        return {
            "email": "sumithu.dev@gmail.com",
            "name": "Student",
            "entityId": resolved_srn or "R24EA807",
        }

    def notify_material_uploaded(
        self,
        title: str,
        unit_name: str = "Unit 3: Deep Neural Networks",
        uploaded_by: str = "Dr. Ramesh Kumar",
        course: str = "AIML-401 Deep Learning",
        target_srn: str = "STU-807",
    ) -> Dict[str, Any]:
        contact = self.get_student_contact(target_srn)
        res = send_email_smtp(
            contact["email"],
            "doc_upload",
            {
                "name": contact["name"],
                "entityId": contact["entityId"],
                "title": title,
                "unit": unit_name,
                "uploadedBy": uploaded_by,
                "course": course,
            },
        )
        res["recipient"] = contact
        return res

    def notify_assignment(
        self,
        title: str,
        due_date: str = "2026-11-10",
        marks: str = "10 Marks",
        course: str = "AIML-401 Deep Learning",
        target_srn: str = "STU-807",
    ) -> Dict[str, Any]:
        contact = self.get_student_contact(target_srn)
        res = send_email_smtp(
            contact["email"],
            "assignment",
            {
                "name": contact["name"],
                "entityId": contact["entityId"],
                "title": title,
                "dueDate": due_date,
                "marks": marks,
                "course": course,
            },
        )
        res["recipient"] = contact
        return res

    def notify_attendance_alert(
        self,
        attendance_rate: str = "68.0%",
        threshold: str = "75.0%",
        course: str = "AIML-401 Deep Learning",
        target_srn: str = "STU-807",
    ) -> Dict[str, Any]:
        contact = self.get_student_contact(target_srn)
        res = send_email_smtp(
            contact["email"],
            "attendance",
            {
                "name": contact["name"],
                "entityId": contact["entityId"],
                "att": str(attendance_rate),
                "threshold": str(threshold),
                "course": course,
            },
        )
        res["recipient"] = contact
        return res

    def notify_dice_recourse(
        self,
        target_srn: str = "R24EA895",
        advice: str = "",
        weak_topics: Optional[List[str]] = None,
        targets_str: str = "",
        projected_pass_prob: float = 76.5,
        course: str = "AIML-401 Deep Learning",
    ) -> Dict[str, Any]:
        contact = self.get_student_contact(target_srn)
        weak_list = weak_topics or [
            "Multivariable Calculus: Partial Derivatives",
            "Multivariate Chain Rule & Graph Propagation",
            "Reverse-Mode Autodiff & Backpropagation",
        ]
        res = send_email_smtp(
            contact["email"],
            "dice_plan",
            {
                "name": contact["name"],
                "entityId": contact["entityId"],
                "course": course,
                "advice": advice or "Attend upcoming lectures and complete the 5-day remedial drills.",
                "weakTopics": ", ".join(weak_list),
                "targets": targets_str or "Attendance >= 75.0%, IA-2 >= 18/30",
                "projectedPass": f"{projected_pass_prob}%",
            },
        )
        res["recipient"] = contact
        res["advice"] = advice
        res["weak_topics"] = weak_list
        res["targets"] = targets_str
        res["projected_pass_prob"] = projected_pass_prob
        return res


notification_service = NotificationService()
