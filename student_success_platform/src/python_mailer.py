"""
Native Python SMTP Mailer (Replaces Node.js smtp_mailer.js Subprocess — P1-13)
===========================================================================
Uses standard-library `smtplib` and `email.mime` with zero external shell
or Node subprocess invocation. If SMTP_HOST/SMTP_USER/SMTP_PASS are unset
or example placeholders, returns a clean structured preview without failing.
"""

from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
import html
import os
import smtplib
from typing import Any, Dict


def _escape(val: Any) -> str:
    return html.escape(str(val or ""))


def build_email_content(email_type: str, params: Dict[str, Any]) -> Dict[str, str]:
    """Build institutional HTML email subject and body safely."""
    name = _escape(params.get("name", "Student"))
    entity_id = _escape(params.get("entityId", ""))
    course = _escape(params.get("course", "AIML-401 Deep Learning"))
    title = _escape(params.get("title", "Academic Update"))

    if email_type == "otp":
        otp = _escape(params.get("otp", ""))
        subject = "Verification Code — REVA Smart Campus Platform"
        body_html = (
            f"<h2>One-Time Verification Code</h2>"
            f"<p>Hello <strong>{name}</strong> ({entity_id}),</p>"
            f"<p>Your 6-digit login verification code is: "
            f"<strong style='font-size:22px;letter-spacing:4px;'>{otp}</strong></p>"
            f"<p>Valid for <strong>5 minutes</strong>. Never share this code.</p>"
        )
    elif email_type == "assignment":
        due = _escape(params.get("dueDate", ""))
        marks = _escape(params.get("marks", "10 Marks"))
        subject = f"New Assignment: {title} ({course})"
        body_html = (
            f"<h2>New Assignment Posted</h2>"
            f"<p>Course: <strong>{course}</strong></p>"
            f"<p>Title: <strong>{title}</strong> | Due: {due} | Max Marks: {marks}</p>"
        )
    elif email_type == "attendance":
        att = _escape(params.get("att", "0%"))
        thresh = _escape(params.get("threshold", "75.0%"))
        subject = f"Attendance Advisory ({course}): {att}"
        body_html = (
            f"<h2>Attendance Update</h2>"
            f"<p>Hello <strong>{name}</strong>, your recorded attendance in <strong>{course}</strong> is <strong>{att}</strong> "
            f"(Minimum requirement: {thresh}).</p>"
        )
    elif email_type == "dice_plan":
        advice = _escape(params.get("advice", ""))
        weak_topics = _escape(params.get("weakTopics", ""))
        targets = _escape(params.get("targets", ""))
        subject = f"Personalized Remedial Plan — {course}"
        body_html = (
            f"<h2>Actionable Remedial Plan (Simulated Guidance)</h2>"
            f"<p>Hello <strong>{name}</strong>,</p>"
            f"<p><strong>Focus Topics:</strong> {weak_topics}</p>"
            f"<p><strong>Target Shifts:</strong> {targets}</p>"
            f"<p>{advice}</p>"
        )
    else:
        unit = _escape(params.get("unit", "Course Module"))
        by = _escape(params.get("uploadedBy", "Faculty"))
        subject = f"New Learning Material: {title} ({course})"
        body_html = (
            f"<h2>New Faculty Material Indexed</h2>"
            f"<p><strong>{by}</strong> uploaded <strong>{title}</strong> ({unit}) for <strong>{course}</strong>.</p>"
        )

    wrapped_html = (
        "<div style='font-family:Segoe UI,Arial,sans-serif;max-width:560px;padding:20px;border:1px solid #e2e8f0;border-radius:8px;'>"
        f"{body_html}"
        "<hr style='border:none;border-top:1px solid #e2e8f0;margin:16px 0;'/>"
        "<p style='font-size:11px;color:#64748b;'>REVA University Smart Campus Intelligence Platform (PACD-RAG)</p>"
        "</div>"
    )
    return {"subject": subject, "html": wrapped_html}


def send_email_smtp(
    to_email: str,
    email_type: str,
    params: Dict[str, Any],
) -> Dict[str, Any]:
    """Send email via Python smtplib or return structured local preview if SMTP unconfigured."""
    forward_to = os.getenv("SMTP_FORWARD_TO", "").strip()
    recipient = forward_to or to_email
    content = build_email_content(email_type, params)

    smtp_host = os.getenv("SMTP_HOST", "").strip()
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_user = os.getenv("SMTP_USER", "").strip()
    smtp_pass = os.getenv("SMTP_PASS", "").strip()
    smtp_from = os.getenv("SMTP_FROM", smtp_user or "no-reply@reva.edu.in")
    use_ssl = os.getenv("SMTP_SECURE", "false").lower() == "true"

    is_placeholder = (
        not smtp_host
        or smtp_host == "smtp.example.com"
        or not smtp_user
        or "your_smtp" in smtp_user
        or not smtp_pass
        or "your_smtp" in smtp_pass
    )

    if is_placeholder:
        return {
            "success": True,
            "transport": "python-smtplib-local-preview",
            "recipient": recipient,
            "subject": content["subject"],
            "previewUrl": None,
            "note": "SMTP credentials unconfigured; logged locally without external network dispatch.",
        }

    msg = MIMEMultipart("alternative")
    msg["Subject"] = content["subject"]
    msg["From"] = smtp_from
    msg["To"] = recipient
    msg.attach(MIMEText(content["html"], "html", "utf-8"))

    try:
        if use_ssl:
            with smtplib.SMTP_SSL(smtp_host, smtp_port, timeout=10) as server:
                server.login(smtp_user, smtp_pass)
                server.sendmail(smtp_from, [recipient], msg.as_string())
        else:
            with smtplib.SMTP(smtp_host, smtp_port, timeout=10) as server:
                server.starttls()
                server.login(smtp_user, smtp_pass)
                server.sendmail(smtp_from, [recipient], msg.as_string())
        return {
            "success": True,
            "transport": "python-smtplib",
            "recipient": recipient,
            "subject": content["subject"],
        }
    except Exception as exc:
        return {
            "success": False,
            "transport": "python-smtplib-error",
            "recipient": recipient,
            "error": str(exc),
        }
