from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.dependencies import get_current_user
from app.services.auth_service import (
    AuthError,
    AuthUser,
    DuplicateUserError,
    InvalidCredentialsError,
    auth_service,
)

router = APIRouter(prefix="/api/auth", tags=["Auth"])


class AuthRequest(BaseModel):
    email: str = Field(min_length=5, max_length=120)
    password: str = Field(min_length=6, max_length=128)


@router.post("/signup", status_code=status.HTTP_201_CREATED)
def signup(payload: AuthRequest) -> dict:
    try:
        return auth_service.signup(payload.email, payload.password)
    except DuplicateUserError as error:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(error)) from error
    except AuthError as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from error


@router.post("/login")
def login(payload: AuthRequest) -> dict:
    try:
        return auth_service.login(payload.email, payload.password)
    except InvalidCredentialsError as error:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(error)) from error
    except AuthError as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from error


@router.get("/me")
def me(user: AuthUser = Depends(get_current_user)) -> dict:
    return {"user": {"email": user.email}}
