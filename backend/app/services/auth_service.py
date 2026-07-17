"""Minimal email/password auth for the interview app."""

from __future__ import annotations

import hashlib
import hmac
import json
import re
import secrets
import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PASSWORD_ITERATIONS = 260_000


class AuthError(ValueError):
    """Base auth exception."""


class DuplicateUserError(AuthError):
    """Raised when a signup email already exists."""


class InvalidCredentialsError(AuthError):
    """Raised when login credentials are invalid."""


@dataclass(frozen=True)
class AuthUser:
    email: str


class AuthService:
    """Small file-backed user store with in-memory auth tokens."""

    def __init__(self) -> None:
        backend_root = Path(__file__).resolve().parents[2]
        self._path = backend_root / "data" / "users.json"
        self._lock = threading.RLock()
        self._tokens: dict[str, str] = {}

    def signup(self, email: str, password: str) -> dict[str, Any]:
        normalized_email = self._normalize_email(email)
        self._validate_password(password)
        with self._lock:
            users = self._load_users()
            if normalized_email in users:
                raise DuplicateUserError("An account with this email already exists. Please log in.")

            salt = secrets.token_hex(16)
            users[normalized_email] = {
                "email": normalized_email,
                "salt": salt,
                "password_hash": self._hash_password(password, salt),
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
            self._save_users(users)
            return self._create_session(normalized_email)

    def login(self, email: str, password: str) -> dict[str, Any]:
        normalized_email = self._normalize_email(email)
        with self._lock:
            users = self._load_users()
            user = users.get(normalized_email)
            if user is None:
                raise InvalidCredentialsError("Invalid email or password.")

            expected = str(user.get("password_hash", ""))
            salt = str(user.get("salt", ""))
            actual = self._hash_password(password, salt)
            if not hmac.compare_digest(expected, actual):
                raise InvalidCredentialsError("Invalid email or password.")

            return self._create_session(normalized_email)

    def user_from_token(self, token: str) -> AuthUser:
        with self._lock:
            email = self._tokens.get(token)
        if not email:
            raise InvalidCredentialsError("Please log in again.")
        return AuthUser(email=email)

    def _create_session(self, email: str) -> dict[str, Any]:
        token = secrets.token_urlsafe(32)
        self._tokens[token] = email
        return {
            "token": token,
            "user": {
                "email": email,
            },
        }

    def _load_users(self) -> dict[str, dict[str, Any]]:
        if not self._path.exists():
            return {}
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}
        return data if isinstance(data, dict) else {}

    def _save_users(self, users: dict[str, dict[str, Any]]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        temp_path = self._path.with_suffix(".tmp")
        temp_path.write_text(json.dumps(users, indent=2), encoding="utf-8")
        temp_path.replace(self._path)

    @staticmethod
    def _normalize_email(email: str) -> str:
        normalized = email.strip().casefold()
        if not EMAIL_RE.match(normalized):
            raise AuthError("Please enter a valid email address.")
        return normalized

    @staticmethod
    def _validate_password(password: str) -> None:
        if len(password) < 6:
            raise AuthError("Password must be at least 6 characters long.")

    @staticmethod
    def _hash_password(password: str, salt: str) -> str:
        return hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt.encode("utf-8"),
            PASSWORD_ITERATIONS,
        ).hex()


auth_service = AuthService()
