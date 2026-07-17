"""Render final interview reports for download and email."""

from __future__ import annotations

from html import escape
from typing import Any


def report_filename(report: dict[str, Any]) -> str:
    candidate = str(report.get("candidate_name") or "candidate").strip().lower()
    safe_candidate = "".join(char if char.isalnum() else "-" for char in candidate).strip("-")
    return f"{safe_candidate or 'candidate'}-interview-report.html"


def render_report_text(report: dict[str, Any]) -> str:
    lines = [
        "AI Interview Report",
        f"Candidate: {report.get('candidate_name', 'Candidate')}",
        f"Email: {report.get('candidate_email', '')}",
        f"Target role: {report.get('target_role', '')}",
        f"Final score: {report.get('final_score', 0)}/{report.get('max_score', 10)}",
        "",
        str(report.get("summary", "")),
        "",
        "Strengths:",
        *_list_lines(report.get("strengths", [])),
        "",
        "Focus areas:",
        *_list_lines(report.get("improvements", [])),
        "",
        "Practice plan:",
        str(report.get("recommendation", "")),
        "",
        "Round breakdown:",
    ]
    for index, question in enumerate(report.get("questions", []), start=1):
        lines.extend(
            [
                f"{index}. {question.get('topic', 'Round')} - {question.get('score', 0)}/{question.get('max_score', 4)}",
                f"Question: {question.get('prompt', '')}",
                f"Feedback: {question.get('feedback', '')}",
                f"Tip: {question.get('coaching_tip', '')}",
                "",
            ]
        )
    return "\n".join(lines)


def render_report_html(report: dict[str, Any]) -> str:
    strengths = "".join(f"<li>{escape(str(item))}</li>" for item in report.get("strengths", []))
    improvements = "".join(f"<li>{escape(str(item))}</li>" for item in report.get("improvements", []))
    rows = "".join(_render_question_row(index, item) for index, item in enumerate(report.get("questions", []), start=1))
    return f"""<!doctype html>
<html>
<head>
  <meta charset="utf-8">
  <title>AI Interview Report</title>
  <style>
    body {{ margin: 0; background: #f6f3ec; color: #1f2929; font-family: Arial, sans-serif; }}
    main {{ max-width: 860px; margin: 32px auto; padding: 32px; background: #fffefa; border: 1px solid #d9d7ce; border-radius: 12px; }}
    h1 {{ margin: 0 0 8px; font-size: 34px; }}
    h2 {{ margin-top: 30px; font-size: 18px; }}
    .meta {{ color: #647170; line-height: 1.6; }}
    .score {{ display: inline-block; margin: 22px 0; padding: 14px 18px; border-radius: 10px; background: #134e4a; color: white; font-size: 22px; font-weight: 700; }}
    ul {{ padding-left: 20px; }}
    li {{ margin: 8px 0; }}
    .question {{ border-top: 1px solid #e6e4dc; padding: 18px 0; }}
    .topic {{ color: #e6532a; font-weight: 700; }}
    .muted {{ color: #647170; }}
  </style>
</head>
<body>
  <main>
    <h1>AI Interview Report</h1>
    <div class="meta">
      <div><strong>Candidate:</strong> {escape(str(report.get("candidate_name", "Candidate")))}</div>
      <div><strong>Email:</strong> {escape(str(report.get("candidate_email", "")))}</div>
      <div><strong>Target role:</strong> {escape(str(report.get("target_role", "")))}</div>
    </div>
    <div class="score">{escape(str(report.get("final_score", 0)))}/{escape(str(report.get("max_score", 10)))}</div>
    <p>{escape(str(report.get("summary", "")))}</p>
    <h2>What went well</h2>
    <ul>{strengths}</ul>
    <h2>Where to focus</h2>
    <ul>{improvements}</ul>
    <h2>Practice plan</h2>
    <p>{escape(str(report.get("recommendation", "")))}</p>
    <h2>Round breakdown</h2>
    {rows}
  </main>
</body>
</html>"""


def _list_lines(items: Any) -> list[str]:
    if not isinstance(items, list):
        return ["- None"]
    return [f"- {item}" for item in items] or ["- None"]


def _render_question_row(index: int, question: Any) -> str:
    if not isinstance(question, dict):
        return ""
    return f"""
    <section class="question">
      <div class="topic">Round {index}: {escape(str(question.get("topic", "Technical")))}</div>
      <p><strong>Score:</strong> {escape(str(question.get("score", 0)))}/{escape(str(question.get("max_score", 4)))}</p>
      <p><strong>Question:</strong> {escape(str(question.get("prompt", "")))}</p>
      <p><strong>Feedback:</strong> {escape(str(question.get("feedback", "")))}</p>
      <p class="muted"><strong>Tip:</strong> {escape(str(question.get("coaching_tip", "")))}</p>
    </section>
"""
