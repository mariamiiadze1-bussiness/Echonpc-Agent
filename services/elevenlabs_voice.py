"""Session-safe ElevenLabs speech synthesis for NPC dialogue only."""
from __future__ import annotations

import html
import json
import logging
import re
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from services.configuration import setting

LOGGER = logging.getLogger("echonpc.voice")
MODEL_ID = "eleven_flash_v2_5"
MAX_SPEECH_CHARS = 1000
MAX_AUDIO_BYTES = 1_500_000
VOICE_ENV = {
    "merchant_01": "ALDRIC_VOICE_ID",
    "knight_01": "VALEN_VOICE_ID",
    "mage_01": "LYRA_VOICE_ID",
}


class VoiceUnavailable(RuntimeError):
    """Safe failure used when TTS configuration or generation is unavailable."""


def clean_dialogue_for_speech(text: str, npc_name: str = "") -> str:
    """Remove formatting and obvious non-dialogue annotations before TTS."""
    spoken = html.unescape(str(text or ""))
    spoken = re.sub(r"(?is)```.*?```", " ", spoken)
    spoken = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", spoken)
    spoken = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", spoken)
    spoken = re.sub(r"<[^>]*>", " ", spoken)
    spoken = re.sub(r"(?im)^\s{0,3}#{1,6}\s*", "", spoken)
    spoken = re.sub(r"(?m)^\s*>\s?", "", spoken)
    spoken = re.sub(r"(?m)^\s*(?:[-*+]\s+|\d+[.)]\s+)", "", spoken)
    spoken = re.sub(r"(?im)^[ \t]*(?:memory|memories|relationship(?:_event)?|metadata|status)[ \t]*:[ \t]*[^\r\n]*$", " ", spoken)
    spoken = re.sub(r"\[[^\]]{1,100}\]", " ", spoken)
    spoken = re.sub(r"(?<!\w)[*_~`]+|[*_~`]+(?!\w)", "", spoken)
    if npc_name:
        spoken = re.sub(rf"(?i)^\s*{re.escape(npc_name)}\s*:\s*", "", spoken)
    spoken = re.sub(r"\s+", " ", spoken).strip()
    if len(spoken) > MAX_SPEECH_CHARS:
        spoken = spoken[:MAX_SPEECH_CHARS].rsplit(" ", 1)[0].rstrip(" ,;:")
    return spoken


def _voice_configuration(npc_id: str) -> tuple[str, str]:
    env_name = VOICE_ENV.get(npc_id)
    api_key = setting("ELEVENLABS_API_KEY")
    voice_id = setting(env_name) if env_name else ""
    if not api_key or not voice_id:
        missing = [name for name, value in (("ELEVENLABS_API_KEY", api_key), (env_name or "NPC voice mapping", voice_id)) if not value]
        LOGGER.warning("ElevenLabs TTS is missing configuration: %s.", ", ".join(missing))
        raise VoiceUnavailable("Voice configuration is missing.")
    configured_ids = [setting(name) for name in VOICE_ENV.values()]
    configured_ids = [value for value in configured_ids if value]
    if len(configured_ids) != len(set(configured_ids)):
        LOGGER.warning("ElevenLabs TTS voice IDs are not distinct across NPCs.")
        raise VoiceUnavailable("NPC voice IDs must be distinct.")
    return api_key, voice_id


def synthesize_npc_speech(npc_id: str, text: str, npc_name: str = "") -> bytes:
    """Request MP3 speech for one NPC reply; never pass prompts or memory records."""
    api_key, voice_id = _voice_configuration(npc_id)
    spoken = clean_dialogue_for_speech(text, npc_name)
    if not spoken:
        raise VoiceUnavailable("There is no dialogue to speak.")

    url = f"https://api.elevenlabs.io/v1/text-to-speech/{quote(voice_id, safe='')}/stream?output_format=mp3_44100_128"
    body = json.dumps({
        "text": spoken,
        "model_id": MODEL_ID,
        "voice_settings": {"stability": 0.55, "similarity_boost": 0.75},
    }).encode("utf-8")
    request = Request(url, data=body, headers={
        "xi-api-key": api_key,
        "Content-Type": "application/json",
        "Accept": "audio/mpeg",
    }, method="POST")
    try:
        with urlopen(request, timeout=25) as response:
            audio = response.read(MAX_AUDIO_BYTES + 1)
            if response.status != 200 or not audio or len(audio) > MAX_AUDIO_BYTES:
                LOGGER.warning("ElevenLabs TTS returned unusable audio (HTTP %s, bytes=%s).", response.status, len(audio))
                raise VoiceUnavailable("Voice provider returned unusable audio.")
            if not (audio.startswith(b"ID3") or (len(audio) > 1 and audio[0] == 0xFF and audio[1] & 0xE0 == 0xE0)):
                LOGGER.warning("ElevenLabs TTS returned a non-MP3 response (HTTP %s, bytes=%s).", response.status, len(audio))
                raise VoiceUnavailable("Voice provider returned unusable audio.")
            return audio
    except HTTPError as exc:
        code, message = _provider_error_detail(exc, api_key)
        LOGGER.warning("ElevenLabs TTS request failed (HTTP %s, code=%s): %s", exc.code, code or "unknown", message or "No provider message supplied.")
    except (URLError, TimeoutError, OSError) as exc:
        LOGGER.warning("ElevenLabs TTS request failed (%s).", type(exc).__name__)
    except VoiceUnavailable:
        raise
    except Exception as exc:
        LOGGER.warning("ElevenLabs TTS request failed (%s).", type(exc).__name__)
    raise VoiceUnavailable("Voice generation is unavailable.")


def _provider_error_detail(error: HTTPError, api_key: str = "") -> tuple[str, str]:
    """Extract only a bounded, sanitized provider message; never log headers or secrets."""
    try:
        raw = error.read(4096).decode("utf-8", errors="replace")
        payload: Any = json.loads(raw)
    except Exception:
        payload = None
    code = ""
    message = ""
    if isinstance(payload, dict):
        detail = payload.get("detail", payload)
        if isinstance(detail, dict):
            code = str(detail.get("status") or detail.get("code") or "")
            message = str(detail.get("message") or detail.get("detail") or "")
            if not message and isinstance(detail.get("errors"), list) and detail["errors"]:
                first = detail["errors"][0]
                message = str(first.get("message", "") if isinstance(first, dict) else first)
        elif isinstance(detail, str):
            message = detail
        if not message:
            message = str(payload.get("message") or payload.get("error") or "")
    message = re.sub(r"[\r\n\t]+", " ", message)
    if api_key:
        message = message.replace(api_key, "[redacted credential]")
    message = re.sub(r"(?i)(?:bearer\s+|xi-api-key\s*)[A-Za-z0-9._-]{8,}", "[redacted credential]", message)
    message = re.sub(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b", "[redacted email]", message)
    message = re.sub(r"\b[A-Za-z0-9_-]{48,}\b", "[redacted value]", message)
    return code[:80], message[:240]
