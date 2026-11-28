"""Session-safe ElevenLabs speech synthesis for NPC dialogue only."""
from __future__ import annotations

import html
import json
import logging
import re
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
        raise VoiceUnavailable("Voice configuration is missing.")
    configured_ids = [setting(name) for name in VOICE_ENV.values()]
    configured_ids = [value for value in configured_ids if value]
    if len(configured_ids) != len(set(configured_ids)):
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
                raise VoiceUnavailable("Voice provider returned unusable audio.")
            return audio
    except HTTPError as exc:
        LOGGER.warning("ElevenLabs TTS request failed (HTTP %s).", exc.code)
    except (URLError, TimeoutError, OSError) as exc:
        LOGGER.warning("ElevenLabs TTS request failed (%s).", type(exc).__name__)
    except VoiceUnavailable:
        raise
    except Exception as exc:
        LOGGER.warning("ElevenLabs TTS request failed (%s).", type(exc).__name__)
    raise VoiceUnavailable("Voice generation is unavailable.")
