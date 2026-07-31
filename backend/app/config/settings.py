import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

BACKEND_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(BACKEND_ROOT / ".env")

PLACEHOLDER_VALUES = {
    "your_app_password",
    "your_email@example.com",
    "your_gemini_api_key_here",
    "your_key_here",
    "your_model_here",
}

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"


def _get_str(name: str) -> str | None:
    value = os.getenv(name)
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned or cleaned in PLACEHOLDER_VALUES:
        return None
    return cleaned


def _get_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _get_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default


def _get_list(name: str, default: list[str]) -> list[str]:
    value = os.getenv(name)
    if value is None:
        return default
    items = [item.strip() for item in value.split(",") if item.strip()]
    return items or default


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str | None = _get_str("GEMINI_API_KEY")
    gemini_model: str = _get_str("GEMINI_MODEL") or DEFAULT_GEMINI_MODEL
    cors_origins: list[str] = field(
        default_factory=lambda: _get_list("CORS_ORIGINS", ["http://localhost:3000"])
    )
    smtp_host: str | None = _get_str("SMTP_HOST")
    smtp_port: int = _get_int("SMTP_PORT", 587)
    smtp_username: str | None = _get_str("SMTP_USERNAME")
    smtp_password: str | None = _get_str("SMTP_PASSWORD")
    smtp_from_email: str | None = _get_str("SMTP_FROM_EMAIL")
    smtp_use_tls: bool = _get_bool("SMTP_USE_TLS", True)


settings = Settings()
