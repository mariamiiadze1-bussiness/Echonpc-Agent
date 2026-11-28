from __future__ import annotations

import os
import logging
import re
from typing import Any

from groq import APIConnectionError, APIStatusError, APITimeoutError, AuthenticationError, Groq, RateLimitError

from agent.schemas import NPCTurn

DEFAULT_MODEL = "openai/gpt-oss-20b"
logger = logging.getLogger("echonpc.groq")


class AgentUnavailable(RuntimeError):
    """A safe, user-facing error from model configuration or inference."""


class StructuredOutputUnavailable(AgentUnavailable):
    """The combined schema request failed but plain dialogue may still work."""


def model_name() -> str:
    return os.environ.get("GROQ_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL


def generate_structured_turn(messages: list[dict[str, str]]) -> str:
    api_key = os.environ.get("GROQ_API_KEY", "").strip()
    if not api_key:
        raise AgentUnavailable("Groq is not configured. Add GROQ_API_KEY to Streamlit secrets.")
    try:
        client = Groq(api_key=api_key, timeout=30.0, max_retries=1)
        response = client.chat.completions.create(
            model=model_name(),
            messages=messages,
            max_completion_tokens=900,
            response_format={
                "type": "json_schema",
                "json_schema": {
                    "name": "echonpc_turn",
                    "strict": True,
                    "schema": NPCTurn.model_json_schema(),
                },
            },
        )
    except AuthenticationError as exc:
        _log_provider_error(exc, api_key)
        raise AgentUnavailable("Groq rejected the configured API key. Check GROQ_API_KEY.") from exc
    except RateLimitError as exc:
        _log_provider_error(exc, api_key)
        raise AgentUnavailable("Groq is temporarily rate limited. Please wait and retry.") from exc
    except APITimeoutError as exc:
        _log_provider_error(exc, api_key)
        raise AgentUnavailable("Groq did not respond in time. Your message is saved; retry it shortly.") from exc
    except APIConnectionError as exc:
        _log_provider_error(exc, api_key)
        raise AgentUnavailable("The AI service could not be reached. Check your connection and retry.") from exc
    except APIStatusError as exc:
        _log_provider_error(exc, api_key)
        if exc.status_code in (400, 422):
            raise StructuredOutputUnavailable("Groq rejected the structured response request.") from exc
        raise AgentUnavailable("The AI service could not complete this turn. Please retry later.") from exc
    except Exception as exc:
        _log_provider_error(exc, api_key)
        raise AgentUnavailable("The AI service is unavailable. Please retry later.") from exc
    if not response.choices or not response.choices[0].message.content:
        raise AgentUnavailable("The AI returned no response. Your message is saved; retry it.")
    return response.choices[0].message.content


def generate_text_reply(messages: list[dict[str, str]]) -> str:
    """Generate dialogue without memory fields if structured output is unavailable."""
    api_key = os.environ.get("GROQ_API_KEY", "").strip()
    if not api_key:
        raise AgentUnavailable("Groq is not configured. Add GROQ_API_KEY to Streamlit secrets.")
    fallback_messages = [dict(message) for message in messages]
    if fallback_messages and fallback_messages[0].get("role") == "system":
        fallback_messages[0]["content"] += (
            "\n\nFor this fallback request, generate only the NPC's natural in-character dialogue. "
            "Do not output JSON or memory/relationship metadata. Answer the player's actual message; "
            "if it is unclear, ask a natural clarification in character."
        )
    try:
        client = Groq(api_key=api_key, timeout=30.0, max_retries=1)
        response = client.chat.completions.create(
            model=model_name(), messages=fallback_messages, max_completion_tokens=600,
        )
    except (AuthenticationError, RateLimitError, APITimeoutError, APIConnectionError, APIStatusError) as exc:
        _log_provider_error(exc, api_key)
        raise AgentUnavailable("The AI service could not complete this turn. Please retry shortly.") from exc
    except Exception as exc:
        _log_provider_error(exc, api_key)
        raise AgentUnavailable("The AI service is unavailable. Please retry later.") from exc
    if not response.choices or not response.choices[0].message.content:
        raise AgentUnavailable("The AI returned no dialogue. Your message is saved; retry it shortly.")
    reply = response.choices[0].message.content.strip()
    if not reply or len(reply) > 1200:
        raise AgentUnavailable("The AI returned an unusable dialogue response. Your message is saved; retry it.")
    return reply


def _log_provider_error(exc: Exception, api_key: str) -> None:
    """Log bounded provider diagnostics without request content or credentials."""
    status = getattr(exc, "status_code", None)
    body = getattr(exc, "body", None)
    error = body.get("error", body) if isinstance(body, dict) else {}
    code = error.get("code") if isinstance(error, dict) else None
    message = error.get("message") if isinstance(error, dict) else None
    if not message:
        message = getattr(exc, "message", "")
    detail = str(message or "")
    detail = re.sub(
        r"(?i)bearer\s+\S+|gsk_[A-Za-z0-9_-]+|(?:api[_ -]?key|access[_ -]?token|refresh[_ -]?token|secret)\s*[:=]\s*\S+",
        "[REDACTED]", detail,
    )
    if api_key:
        detail = detail.replace(api_key, "[REDACTED]")
    detail = " ".join(detail.split())[:400]
    logger.error("Groq request failed: exception=%s status=%s code=%s message=%s",
                 type(exc).__name__, status, str(code or "")[:80], detail or "(no provider message)")
