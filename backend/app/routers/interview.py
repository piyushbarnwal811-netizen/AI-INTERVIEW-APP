from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from pydantic import BaseModel, Field

from app.dependencies import get_current_user
from app.services.auth_service import AuthUser
from app.services.interview_engine import ActiveInterviewError, interview_manager
from app.services.report_renderer import report_filename
from app.services.resume_parser import extract_text

router = APIRouter(prefix="/api/interview", tags=["Interview"])


class AnswerRequest(BaseModel):
    session_id: str = Field(min_length=1)
    answer: str = Field(min_length=1, max_length=6000)


@router.post("/start", status_code=status.HTTP_201_CREATED)
async def start_interview(
    candidate_name: str = Form(default="", max_length=60),
    target_role: str = Form(default="Software Engineer", max_length=80),
    difficulty: Literal["beginner", "intermediate", "advanced"] = Form(default="intermediate"),
    resume_text: str = Form(default=""),
    resume_file: UploadFile | None = File(default=None),
    user: AuthUser = Depends(get_current_user),
) -> dict:
    try:
        parsed_resume = resume_text
        if resume_file is not None and resume_file.filename:
            parsed_resume = extract_text(resume_file.filename, await resume_file.read())

        return interview_manager.start(
            candidate_name=candidate_name,
            target_role=target_role,
            difficulty=difficulty,
            resume_text=parsed_resume,
            user_email=user.email,
        )
    except ActiveInterviewError as error:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(error)) from error
    except (RuntimeError, ValueError) as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from error


@router.post("/message")
def send_answer(payload: AnswerRequest, user: AuthUser = Depends(get_current_user)) -> dict:
    try:
        return interview_manager.answer(payload.session_id, payload.answer, user.email)
    except KeyError as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(error)) from error
    except PermissionError as error:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from error


@router.get("/session/{session_id}")
def get_session(session_id: str, user: AuthUser = Depends(get_current_user)) -> dict:
    try:
        return interview_manager.get_session(session_id, user.email)
    except KeyError as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(error)) from error
    except PermissionError as error:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(error)) from error


@router.get("/report/{session_id}")
def get_report(session_id: str, user: AuthUser = Depends(get_current_user)) -> dict:
    try:
        return interview_manager.get_report(session_id, user.email)
    except KeyError as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(error)) from error
    except PermissionError as error:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(error)) from error
    except RuntimeError as error:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(error)) from error


@router.get("/report/{session_id}/download")
def download_report(session_id: str, user: AuthUser = Depends(get_current_user)) -> Response:
    try:
        report = interview_manager.get_report(session_id, user.email)
        html = interview_manager.get_report_html(session_id, user.email)
    except KeyError as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(error)) from error
    except PermissionError as error:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(error)) from error
    except RuntimeError as error:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(error)) from error

    return Response(
        content=html,
        media_type="text/html",
        headers={"Content-Disposition": f'attachment; filename="{report_filename(report)}"'},
    )
