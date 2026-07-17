"""Interview state, answer evaluation, and final report generation."""

from __future__ import annotations

import json
import re
import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from app.config.settings import settings
from app.services.email_service import send_report_email
from app.services.gemini_client import call_gemini
from app.services.question_generator import generate_questions
from app.services.report_renderer import render_report_html


@dataclass(frozen=True)
class Question:
    """A technical interview question with the concepts an answer should cover."""

    id: str
    topic: str
    prompt: str
    criteria: tuple[tuple[str, ...], ...]
    follow_up: str
    coaching_tip: str


QUESTIONS: tuple[Question, ...] = (
    Question(
        id="complexity",
        topic="Data Structures",
        prompt=(
            "Suppose you need to frequently append items and also access items by index. "
            "How would you compare an array and a linked list? Include time complexity."
        ),
        criteria=(
            ("array", "dynamic array", "list"),
            ("linked list", "node", "pointer"),
            ("o(1)", "constant", "index"),
            ("o(n)", "linear", "traverse", "traversal"),
        ),
        follow_up=(
            "What is the trade-off for inserting an item in the middle, and why does that "
            "trade-off exist?"
        ),
        coaching_tip="State the operation, then the complexity, then the reason behind it.",
    ),
    Question(
        id="hash-map",
        topic="Data Structures",
        prompt=(
            "How does a hash map achieve fast lookups, and what happens when two keys map "
            "to the same bucket?"
        ),
        criteria=(
            ("hash", "hash function", "hashing"),
            ("bucket", "index", "array"),
            ("collision", "same bucket"),
            ("chaining", "linked list", "open addressing", "probing"),
        ),
        follow_up=(
            "Name one collision-resolution strategy and explain how it finds the correct key."
        ),
        coaching_tip="Mention both the average O(1) lookup and collision handling.",
    ),
    Question(
        id="oop-design",
        topic="Object-Oriented Design",
        prompt=(
            "When would you prefer composition over inheritance? Give a small software example."
        ),
        criteria=(
            ("composition", "has-a", "compose"),
            ("inheritance", "is-a", "extends"),
            ("flexible", "loose coupling", "reuse", "change"),
            ("example", "for example", "such as", "e.g."),
        ),
        follow_up=(
            "Why can deep inheritance hierarchies make a codebase harder to maintain?"
        ),
        coaching_tip="Use a concrete has-a versus is-a example to make your reasoning memorable.",
    ),
    Question(
        id="http-api",
        topic="Backend & APIs",
        prompt=(
            "Explain the difference between GET and POST in a REST API. When would you use each?"
        ),
        criteria=(
            ("get", "retrieve", "read", "fetch"),
            ("post", "create", "submit", "send data"),
            ("idempotent", "safe", "repeat"),
            ("request body", "body", "query parameter", "url"),
        ),
        follow_up=(
            "Which HTTP status code would you return after successfully creating a resource, and why?"
        ),
        coaching_tip="Tie HTTP methods to intent, payload placement, and idempotency.",
    ),
    Question(
        id="database-index",
        topic="Databases",
        prompt=(
            "What is a database index, and why can adding indexes to every column be a bad idea?"
        ),
        criteria=(
            ("index", "b-tree", "lookup", "data structure"),
            ("faster", "speed", "query", "read"),
            ("write", "insert", "update", "delete"),
            ("storage", "space", "maintenance", "overhead"),
        ),
        follow_up=(
            "How would you decide whether a slow query needs an index?"
        ),
        coaching_tip="Good database answers balance read performance against write and storage costs.",
    ),
    Question(
        id="system-design",
        topic="System Design",
        prompt=(
            "Design a URL shortener at a high level. What core components would you choose, "
            "and how would you handle growth?"
        ),
        criteria=(
            ("database", "storage", "persistent", "key value"),
            ("unique", "id", "base62", "hash", "short code"),
            ("api", "service", "redirect", "server"),
            ("cache", "load balancer", "scale", "replica", "partition"),
        ),
        follow_up=(
            "What would you cache first, and what would be the cache key?"
        ),
        coaching_tip="In system design, begin with the request flow before adding scaling details.",
    ),
)


@dataclass
class Evaluation:
    score: int
    feedback: str
    missing_concepts: list[str]
    matched_concepts: int


@dataclass
class Result:
    question_id: str
    topic: str
    prompt: str
    answer: str
    score: int
    feedback: str
    missing_concepts: list[str]
    coaching_tip: str


class ActiveInterviewError(RuntimeError):
    """Raised when a user already has an unfinished interview."""


@dataclass
class InterviewSession:
    id: str
    user_email: str
    candidate_name: str
    target_role: str
    difficulty: str
    created_at: datetime
    completed_at: datetime | None = None
    questions: list[Question] = field(default_factory=list)
    resume_summary: str = ""
    question_index: int = 0
    awaiting_follow_up: bool = False
    first_answer: str = ""
    results: list[Result] = field(default_factory=list)
    finished: bool = False
    email_sent: bool = False
    email_status: str = ""


def _question_from_dict(data: dict[str, object]) -> Question:
    criteria_raw = data.get("criteria", [])
    criteria: list[tuple[str, ...]] = []
    if isinstance(criteria_raw, list):
        for group in criteria_raw:
            if isinstance(group, (list, tuple)):
                terms = tuple(str(term).strip() for term in group if str(term).strip())
                if terms:
                    criteria.append(terms)
    if not criteria:
        criteria = [("example", "experience"), ("trade-off", "reason")]
    return Question(
        id=str(data["id"]),
        topic=str(data["topic"]),
        prompt=str(data["prompt"]),
        criteria=tuple(criteria),
        follow_up=str(data["follow_up"]),
        coaching_tip=str(data["coaching_tip"]),
    )


class GeminiEvaluator:
    """Uses Gemini when configured; callers can always fall back to local scoring."""

    def evaluate(self, question: Question, answer: str) -> Evaluation | None:
        if not settings.gemini_api_key:
            return None

        rubric = [" / ".join(group[:2]) for group in question.criteria]
        prompt = f"""
You are a fair senior software engineering interviewer. Assess this candidate answer.
Question: {question.prompt}
Concepts expected: {", ".join(rubric)}
Candidate answer: {answer}

Return ONLY valid JSON with exactly these keys:
{{"score": 0, "feedback": "short constructive feedback", "missing_concepts": ["concept"]}}
Score must be an integer from 0 to 4. Do not use markdown.
""".strip()
        raw = call_gemini(prompt, timeout=15)
        if not raw:
            return None
        try:
            data = json.loads(raw)
            score = max(0, min(4, int(data["score"])))
            feedback = str(data["feedback"]).strip()
            missing = [str(item) for item in data.get("missing_concepts", [])][:4]
            if not feedback:
                return None
            return Evaluation(score, feedback, missing, 0)
        except (KeyError, TypeError, ValueError, json.JSONDecodeError):
            return None


class InterviewManager:
    """In-memory manager for a focused single-server interview experience."""

    def __init__(self) -> None:
        self._sessions: dict[str, InterviewSession] = {}
        self._active_by_email: dict[str, str] = {}
        self._starting_emails: set[str] = set()
        self._lock = threading.RLock()
        self._gemini = GeminiEvaluator()

    def start(
        self,
        candidate_name: str,
        target_role: str,
        difficulty: str,
        resume_text: str,
        user_email: str,
    ) -> dict[str, Any]:
        clean_resume = resume_text.strip()
        if len(clean_resume) < 40:
            raise ValueError("Upload a resume with enough detail so the AI can prepare personalized questions.")

        email = user_email.strip().casefold()
        with self._lock:
            self._reject_if_active(email)
            self._starting_emails.add(email)

        name = candidate_name.strip() or email.split("@", maxsplit=1)[0] or "Candidate"
        role = target_role.strip() or "Software Engineer"
        level = difficulty if difficulty in {"beginner", "intermediate", "advanced"} else "intermediate"
        try:
            question_data = generate_questions(clean_resume, role, level)
            questions = [_question_from_dict(item) for item in question_data]
            if not questions:
                raise RuntimeError("Could not prepare interview questions. Please try again.")

            session = InterviewSession(
                id=str(uuid.uuid4()),
                user_email=email,
                candidate_name=name[:60],
                target_role=role[:80],
                difficulty=level,
                created_at=datetime.now(timezone.utc),
                questions=questions,
                resume_summary=clean_resume[:500],
            )
            with self._lock:
                self._starting_emails.discard(email)
                self._sessions[session.id] = session
                self._active_by_email[email] = session.id
        except Exception:
            with self._lock:
                self._starting_emails.discard(email)
            raise

        question = questions[0]
        greeting = (
            f"Hello {session.candidate_name}. I have reviewed your resume for the {session.target_role} role. "
            f"I prepared {len(questions)} personalized questions based on your skills and experience. "
            "Think aloud, explain your trade-offs, and take your time."
        )
        return self._payload(session, f"{greeting}\n\nQuestion 1: {question.prompt}")

    def answer(self, session_id: str, answer: str, user_email: str) -> dict[str, Any]:
        clean_answer = answer.strip()
        if not clean_answer:
            raise ValueError("Please enter an answer before sending it.")

        with self._lock:
            session = self._get_session(session_id, user_email)
            if session.finished:
                return self._payload(session, "This interview is already complete.")

            question = session.questions[session.question_index]
            combined_answer = clean_answer
            if session.awaiting_follow_up:
                combined_answer = f"{session.first_answer}\nFollow-up: {clean_answer}"

            evaluation = self._gemini.evaluate(question, combined_answer)
            if evaluation is None:
                evaluation = self._evaluate_locally(question, combined_answer)

            if not session.awaiting_follow_up and evaluation.score < 3:
                session.awaiting_follow_up = True
                session.first_answer = clean_answer
                gap = ", ".join(evaluation.missing_concepts[:2]) or "a little more technical detail"
                message = (
                    f"Thanks. You have started in the right direction, but I want to hear more about "
                    f"{gap}.\n\nFollow-up: {question.follow_up}"
                )
                return self._payload(session, message, evaluation.feedback)

            self._save_result(session, question, combined_answer, evaluation)
            session.awaiting_follow_up = False
            session.first_answer = ""
            session.question_index += 1

            if session.question_index >= len(session.questions):
                session.finished = True
                session.completed_at = datetime.now(timezone.utc)
                self._active_by_email.pop(session.user_email, None)
                email_result = send_report_email(session.user_email, self._build_report(session))
                session.email_sent = email_result.sent
                session.email_status = email_result.detail
                report = self._build_report(session)
                final_message = (
                    "That completes the interview. I have prepared your feedback report with "
                    f"a final score of {report['final_score']}/10."
                )
                return self._payload(session, final_message, evaluation.feedback, report)

            next_question = session.questions[session.question_index]
            transition = self._transition_message(evaluation.score)
            message = (
                f"{transition} {evaluation.feedback}\n\n"
                f"Question {session.question_index + 1}: {next_question.prompt}"
            )
            return self._payload(session, message, evaluation.feedback)

    def get_session(self, session_id: str, user_email: str) -> dict[str, Any]:
        with self._lock:
            session = self._get_session(session_id, user_email)
            report = self._build_report(session) if session.finished else None
            if session.finished:
                question_message = "This interview is complete. Your feedback report is ready."
            else:
                question_message = (
                    f"Question {session.question_index + 1}: "
                    f"{session.questions[session.question_index].prompt}"
                )
            return self._payload(session, question_message, report=report)

    def get_report(self, session_id: str, user_email: str) -> dict[str, Any]:
        with self._lock:
            session = self._get_session(session_id, user_email)
            if not session.finished:
                raise RuntimeError("Finish the interview before requesting the final report.")
            return self._build_report(session)

    def get_report_html(self, session_id: str, user_email: str) -> str:
        return render_report_html(self.get_report(session_id, user_email))

    def _reject_if_active(self, user_email: str) -> None:
        if user_email in self._starting_emails:
            raise ActiveInterviewError("An interview is already being started for this email.")

        active_session_id = self._active_by_email.get(user_email)
        if not active_session_id:
            return

        active_session = self._sessions.get(active_session_id)
        if active_session is None or active_session.finished:
            self._active_by_email.pop(user_email, None)
            return

        raise ActiveInterviewError(
            "An interview is already active for this email. Finish it before starting another one."
        )

    def _get_session(self, session_id: str, user_email: str | None = None) -> InterviewSession:
        session = self._sessions.get(session_id)
        if session is None:
            raise KeyError("Interview session not found. Start a new interview and try again.")
        if user_email is not None and session.user_email != user_email.strip().casefold():
            raise PermissionError("You do not have access to this interview session.")
        return session

    @staticmethod
    def _evaluate_locally(question: Question, answer: str) -> Evaluation:
        normalized = answer.casefold()
        words = re.findall(r"[a-zA-Z0-9+#.-]+", normalized)
        matched = sum(
            any(term.casefold() in normalized for term in concept_group)
            for concept_group in question.criteria
        )
        missing = [
            concept_group[0]
            for concept_group in question.criteria
            if not any(term.casefold() in normalized for term in concept_group)
        ]

        if len(words) < 6:
            score = 1 if matched else 0
        elif matched >= 4 and len(words) >= 20:
            score = 4
        elif matched >= 3:
            score = 3
        elif matched >= 2:
            score = 2
        else:
            score = 1

        if score == 4:
            feedback = "Strong answer: you covered the key ideas and explained the relevant trade-offs."
        elif score == 3:
            feedback = "Good answer. One more precise detail or example would make it even stronger."
        elif score == 2:
            feedback = "You identified part of the idea, but the explanation needs more technical depth."
        else:
            feedback = "The answer needs a clearer explanation of the fundamental concepts."
        return Evaluation(score, feedback, missing, matched)

    @staticmethod
    def _transition_message(score: int) -> str:
        if score >= 4:
            return "Excellent reasoning. Let us raise the level."
        if score >= 3:
            return "Nice work. Let us move to the next area."
        return "Thank you for clarifying. Let us continue."

    def _save_result(
        self,
        session: InterviewSession,
        question: Question,
        answer: str,
        evaluation: Evaluation,
    ) -> None:
        session.results.append(
            Result(
                question_id=question.id,
                topic=question.topic,
                prompt=question.prompt,
                answer=answer,
                score=evaluation.score,
                feedback=evaluation.feedback,
                missing_concepts=evaluation.missing_concepts,
                coaching_tip=question.coaching_tip,
            )
        )

    def _payload(
        self,
        session: InterviewSession,
        assistant_message: str,
        feedback: str | None = None,
        report: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        current_question = None
        if not session.finished:
            question = session.questions[session.question_index]
            current_question = {
                "id": question.id,
                "topic": question.topic,
                "prompt": question.prompt,
                "number": session.question_index + 1,
            }

        return {
            "session_id": session.id,
            "candidate_email": session.user_email,
            "assistant_message": assistant_message,
            "feedback": feedback,
            "status": "completed" if session.finished else "active",
            "awaiting_follow_up": session.awaiting_follow_up,
            "current_question": current_question,
            "progress": {
                "completed": len(session.results),
                "total": len(session.questions),
                "current": min(session.question_index + 1, len(session.questions)),
            },
            "report": report,
        }

    @staticmethod
    def _build_report(session: InterviewSession) -> dict[str, Any]:
        total_possible = len(session.questions) * 4
        earned = sum(result.score for result in session.results)
        final_score = round((earned / total_possible) * 10, 1) if total_possible else 0
        strengths = [
            f"{result.topic}: {result.feedback}"
            for result in session.results
            if result.score >= 3
        ]
        improvements = [
            f"{result.topic}: focus on {', '.join(result.missing_concepts[:2]) or 'clearer technical explanation'}"
            for result in session.results
            if result.score < 3
        ]
        if not strengths:
            strengths = ["You stayed engaged through each round and can build from the feedback below."]
        if not improvements:
            improvements = ["Keep practising concise examples and explicit trade-off discussions."]

        if final_score >= 8:
            summary = "Strong interview performance with solid technical communication."
        elif final_score >= 6:
            summary = "A promising foundation. Sharpen depth and examples to perform more consistently."
        else:
            summary = "Keep practising the fundamentals. Structured answers will quickly improve your results."

        return {
            "candidate_name": session.candidate_name,
            "candidate_email": session.user_email,
            "target_role": session.target_role,
            "final_score": final_score,
            "max_score": 10,
            "completed_at": session.completed_at.isoformat() if session.completed_at else None,
            "email_sent": session.email_sent,
            "email_status": session.email_status,
            "summary": summary,
            "strengths": strengths[:3],
            "improvements": improvements[:4],
            "recommendation": (
                "Use the STAR-style structure for examples: state the context, explain the technical "
                "decision, discuss trade-offs, and finish with the outcome."
            ),
            "questions": [
                {
                    "topic": result.topic,
                    "prompt": result.prompt,
                    "score": result.score,
                    "max_score": 4,
                    "feedback": result.feedback,
                    "coaching_tip": result.coaching_tip,
                }
                for result in session.results
            ],
        }


interview_manager = InterviewManager()
