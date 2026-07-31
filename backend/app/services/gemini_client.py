"""Shared Gemini API helper."""

from __future__ import annotations

import json
import logging
import re
import urllib.error
import urllib.request

from app.config.settings import settings

logger = logging.getLogger(__name__)


def call_gemini(prompt: str, *, timeout: int = 30) -> str | None:
    if not settings.gemini_api_key:
        return None

    body = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode("utf-8")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.gemini_model}:generateContent"
    request = urllib.request.Request(
        url,
        data=body,
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": settings.gemini_api_key,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
        text = payload["candidates"][0]["content"]["parts"][0]["text"].strip()
        return re.sub(r"^```(?:json)?\s*|\s*```$", "", text).strip()
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")[:500]
        logger.warning(
            "Gemini API HTTP %s for model %s: %s",
            error.code,
            settings.gemini_model,
            detail,
        )
        return None
    except urllib.error.URLError as error:
        logger.warning(
            "Gemini API request failed for model %s: %s",
            settings.gemini_model,
            error.reason,
        )
        return None
    except TimeoutError as error:
        logger.warning(
            "Gemini API request timed out for model %s: %s",
            settings.gemini_model,
            error,
        )
        return None
    except (KeyError, TypeError, json.JSONDecodeError):
        logger.warning("Gemini API response parsing failed for model %s", settings.gemini_model, exc_info=True)
        return None
