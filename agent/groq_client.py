from __future__ import annotations

import os
from typing import Any

from groq import APIConnectionError, APIStatusError, APITimeoutError, AuthenticationError, Groq, RateLimitError

from agent.schemas import NPCTurn

DEFAULT_MODEL = "openai/gpt-oss-20b"


class AgentUnavailable(RuntimeError):
    """A safe, user-facing error from model configuration or inference."""


def model_name() -> str:
    return os.environ.get("GROQ_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL


def generate_structured_turn(messages: list[dict[str, str]]) -> str:
    api_key = os.environ.get("GROQ_API_KEY", "").strip()
    if not api_key:
        raise AgentUnavailable("Groq is not configured. Add GROQ_API_KEY to Streamlit secrets.")
    client = Groq(api_key=api_key, timeout=30.0, max_retries=1)
    try:
        response = client.chat.completions.create(
            model=model_name(),
            messages=messages,
            max_completion_tokens=1000,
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
        raise AgentUnavailable("Groq rejected the configured API key. Check GROQ_API_KEY.") from exc
    except RateLimitError as exc:
        raise AgentUnavailable("Groq is temporarily rate limited. Please wait and retry.") from exc
    except APITimeoutError as exc:
        raise AgentUnavailable("Groq did not respond in time. Your message is saved; retry it shortly.") from exc
    except APIConnectionError as exc:
        raise AgentUnavailable("The AI service could not be reached. Check your connection and retry.") from exc
    except APIStatusError as exc:
        if exc.status_code == 400:
            raise AgentUnavailable("Groq rejected the selected model or structured response settings. Check GROQ_MODEL.") from exc
        raise AgentUnavailable("The AI service could not complete this turn. Please retry later.") from exc
    except Exception as exc:
        # Do not log provider exception text: it may contain request details.
        raise AgentUnavailable("The AI service is unavailable. Please retry later.") from exc
    if not response.choices or not response.choices[0].message.content:
        raise AgentUnavailable("The AI returned no response. Your message is saved; retry it.")
    return response.choices[0].message.content
