"""Email delivery for final interview reports."""

from __future__ import annotations

import smtplib
from dataclasses import dataclass
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Any

from app.config.settings import settings
from app.services.report_renderer import render_report_html, render_report_text


@dataclass(frozen=True)
class EmailResult:
    sent: bool
    detail: str


def send_report_email(to_email: str, report: dict[str, Any]) -> EmailResult:
    if not settings.smtp_host or not settings.smtp_from_email:
        return EmailResult(False, "SMTP is not configured on the server.")

    message = MIMEMultipart("alternative")
    message["Subject"] = "Your AI interview report"
    message["From"] = settings.smtp_from_email
    message["To"] = to_email
    message.attach(MIMEText(render_report_text(report), "plain", "utf-8"))
    message.attach(MIMEText(render_report_html(report), "html", "utf-8"))

    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=12) as smtp:
            if settings.smtp_use_tls:
                smtp.starttls()
            if settings.smtp_username and settings.smtp_password:
                smtp.login(settings.smtp_username, settings.smtp_password)
            smtp.sendmail(settings.smtp_from_email, [to_email], message.as_string())
    except OSError as error:
        return EmailResult(False, f"Could not send email: {error}")
    except smtplib.SMTPException as error:
        return EmailResult(False, f"Could not send email: {error}")

    return EmailResult(True, "Report emailed successfully.")
