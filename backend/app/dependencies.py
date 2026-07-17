"""FastAPI dependencies shared across routers."""

from __future__ import annotations

from fastapi import Header, HTTPException, status

from app.services.auth_service import AuthUser, InvalidCredentialsError, auth_service


def get_current_user(authorization: str = Header(default="")) -> AuthUser:
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Please log in before starting the interview.",
        )
    try:
        return auth_service.user_from_token(token)
    except InvalidCredentialsError as error:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(error)) from error
