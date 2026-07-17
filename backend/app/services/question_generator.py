"""Generate interview questions tailored to a candidate resume."""

from __future__ import annotations

import json
import re
from typing import Any

from app.config.settings import settings
from app.services.gemini_client import call_gemini

SKILL_KEYWORDS: tuple[tuple[str, str], ...] = (
    ("python", "Python"),
    ("javascript", "JavaScript"),
    ("typescript", "TypeScript"),
    ("react", "React"),
    ("node", "Node.js"),
    ("java", "Java"),
    ("spring", "Spring Boot"),
    ("sql", "SQL"),
    ("postgres", "PostgreSQL"),
    ("mongodb", "MongoDB"),
    ("aws", "AWS"),
    ("docker", "Docker"),
    ("kubernetes", "Kubernetes"),
    ("fastapi", "FastAPI"),
    ("django", "Django"),
    ("machine learning", "Machine Learning"),
    ("data structure", "Data Structures"),
    ("system design", "System Design"),
    ("rest api", "REST APIs"),
    ("git", "Git"),
)

QUESTION_COUNT = 6


def generate_questions(resume_text: str, target_role: str, difficulty: str) -> list[dict[str, object]]:
    trimmed = resume_text.strip()[:12000]
    gemini_questions = _generate_with_gemini(trimmed, target_role, difficulty)
    if gemini_questions:
        return gemini_questions
    if settings.gemini_api_key:
        raise RuntimeError(
            f"AI question generation failed for Gemini model '{settings.gemini_model}'. "
            "Please check your Gemini API key, model, backend terminal logs, or network and try again."
        )
    return _generate_locally(trimmed, target_role, difficulty)


def _generate_with_gemini(resume_text: str, target_role: str, difficulty: str) -> list[dict[str, object]] | None:
    difficulty_guidance = {
        "beginner": (
            "Ask fundamentals-first questions. Prefer definitions, basic implementation choices, "
            "simple debugging, and small examples from the resume."
        ),
        "intermediate": (
            "Ask practical production questions. Include trade-offs, API/database decisions, "
            "testing, debugging, and moderate system design."
        ),
        "advanced": (
            "Ask senior-level questions. Include architecture, scalability, failure modes, "
            "performance, security, observability, and deep trade-off analysis."
        ),
    }.get(difficulty, "Ask practical production questions with clear trade-offs.")

    prompt = f"""
You are a senior technical interviewer. Read this resume and create exactly {QUESTION_COUNT} interview questions
personalized to the candidate's skills, projects, and experience for a {target_role} role at {difficulty} level.

Difficulty calibration:
{difficulty_guidance}

Every question must match the selected difficulty. Do not ask advanced system-design questions for beginner level.

Resume:
{resume_text}

Return ONLY valid JSON array with {QUESTION_COUNT} objects. Each object must have:
- "id": short snake_case id
- "topic": skill or project area from the resume
- "prompt": one clear interview question referencing their resume where possible
- "criteria": array of 3-4 arrays, each inner array has 2-4 keywords expected in a strong answer
- "follow_up": one deeper follow-up question
- "coaching_tip": one short tip for the candidate

Do not use markdown. Questions must be grounded in the resume content.
""".strip()
    raw = call_gemini(prompt, timeout=45)
    if not raw:
        return None
    try:
        data = json.loads(raw)
        if not isinstance(data, list) or len(data) < QUESTION_COUNT:
            return None
        questions: list[dict[str, object]] = []
        for index, item in enumerate(data[:QUESTION_COUNT]):
            question = _parse_question(item, index)
            if question:
                questions.append(question)
        return questions if len(questions) == QUESTION_COUNT else None
    except (TypeError, ValueError, json.JSONDecodeError):
        return None


def _parse_question(item: Any, index: int) -> dict[str, object] | None:
    if not isinstance(item, dict):
        return None
    prompt = str(item.get("prompt", "")).strip()
    if len(prompt) < 20:
        return None
    criteria_raw = item.get("criteria", [])
    criteria: list[tuple[str, ...]] = []
    if isinstance(criteria_raw, list):
        for group in criteria_raw[:5]:
            if isinstance(group, (list, tuple)):
                terms = tuple(str(term).strip() for term in group if str(term).strip())[:4]
                if terms:
                    criteria.append(terms)
    if not criteria:
        criteria = [("example", "experience", "project"), ("trade-off", "because", "reason")]
    return {
        "id": str(item.get("id") or f"resume_q_{index + 1}").strip()[:40],
        "topic": str(item.get("topic") or "Resume-based").strip()[:60],
        "prompt": prompt,
        "criteria": criteria,
        "follow_up": str(item.get("follow_up") or "Can you go deeper on the technical decisions you made?").strip(),
        "coaching_tip": str(item.get("coaching_tip") or "Use a concrete example from your resume.").strip(),
    }


def _generate_locally(resume_text: str, target_role: str, difficulty: str) -> list[dict[str, object]]:
    normalized = resume_text.casefold()
    skills = [label for keyword, label in SKILL_KEYWORDS if keyword in normalized]
    if not skills:
        skills = ["Software Engineering", "Problem Solving", "Team Collaboration"]

    projects = _extract_projects(resume_text)
    questions: list[dict[str, object]] = []

    if projects:
        project = projects[0]
        questions.append(
            {
                "id": "resume_project_1",
                "topic": "Project Experience",
                "prompt": (
                    f"Your resume mentions work on \"{project}\". Walk me through your role, "
                    "the technical stack you used, and one challenge you solved."
                ),
                "criteria": [
                    ["role", "responsible", "built", "implemented"],
                    ["stack", "technology", "tool", "framework"],
                    ["challenge", "problem", "issue", "bug"],
                    ["outcome", "result", "impact", "improved"],
                ],
                "follow_up": "What would you do differently if you rebuilt that project today?",
                "coaching_tip": "Use STAR: Situation, Task, Action, Result.",
            }
        )

    for index, skill in enumerate(skills[: max(1, QUESTION_COUNT - len(questions))]):
        questions.append(
            {
                "id": f"resume_skill_{index + 1}",
                "topic": skill,
                "prompt": (
                    f"I see {skill} on your resume for a {target_role} role. "
                    f"At a {difficulty} level, explain a real scenario where you applied {skill} "
                    "and the trade-offs you considered."
                ),
                "criteria": [
                    [skill.casefold().split()[0], "used", "applied", "built"],
                    ["example", "project", "work", "experience"],
                    ["trade-off", "because", "reason", "decision"],
                    ["result", "outcome", "impact", "performance"],
                ],
                "follow_up": f"What is a common mistake teams make with {skill}, and how did you avoid it?",
                "coaching_tip": f"Tie your answer to a specific bullet point from your resume involving {skill}.",
            }
        )
        if len(questions) >= QUESTION_COUNT:
            break

    while len(questions) < QUESTION_COUNT:
        questions.append(_fallback_question(len(questions) + 1, target_role))

    return questions[:QUESTION_COUNT]


def _extract_projects(resume_text: str) -> list[str]:
    lines = [line.strip() for line in resume_text.splitlines() if line.strip()]
    projects: list[str] = []
    for line in lines:
        if re.search(r"\b(project|built|developed|created|designed)\b", line, re.I) and 20 < len(line) < 180:
            cleaned = re.sub(r"^[-*\u2022]\s*", "", line)
            projects.append(cleaned[:120])
        if len(projects) >= 3:
            break
    return projects


def _fallback_question(number: int, target_role: str) -> dict[str, object]:
    prompts = (
        (
            "Data Structures",
            "Compare arrays and linked lists for frequent append and index access. Include time complexity.",
            (("array", "list"), ("linked list", "node"), ("o(1)", "constant"), ("o(n)", "linear")),
        ),
        (
            "APIs",
            "Explain when you would use GET versus POST in a REST API for a production service.",
            (("get", "read"), ("post", "create"), ("idempotent", "safe"), ("body", "payload")),
        ),
        (
            "Databases",
            "What is a database index, and when can too many indexes hurt performance?",
            (("index", "lookup"), ("faster", "query"), ("write", "insert"), ("storage", "overhead")),
        ),
    )
    topic, prompt, criteria = prompts[(number - 1) % len(prompts)]
    return {
        "id": f"fallback_{number}",
        "topic": topic,
        "prompt": prompt,
        "criteria": [list(group) for group in criteria],
        "follow_up": "What trade-off would matter most for a high-traffic " + target_role + " system?",
        "coaching_tip": "Ground your answer in a real example from your experience.",
    }
