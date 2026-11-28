from __future__ import annotations

import os
from typing import Any


def setting(name: str, default: str = "") -> str:
    value = os.environ.get(name)
    if value:
        return value.strip()
    try:
        import streamlit as st
        value = st.secrets.get(name, default)
        if isinstance(value, str):
            return value.strip()
        return str(value) if value is not None else default
    except Exception:
        return default


def load_runtime_secrets() -> None:
    """Copy server-only Streamlit secrets into the process environment for SDKs."""
    for key in (
        "GROQ_API_KEY", "GROQ_MODEL", "SUPABASE_URL", "SUPABASE_PUBLISHABLE_KEY",
        "SUPABASE_ANON_KEY", "SUPABASE_SECRET_KEY", "SUPABASE_SERVICE_ROLE_KEY",
        "ELEVENLABS_API_KEY", "ALDRIC_VOICE_ID", "VALEN_VOICE_ID", "LYRA_VOICE_ID",
    ):
        if key not in os.environ:
            value = setting(key)
            if value:
                os.environ[key] = value


def available_configuration() -> dict[str, bool]:
    return {
        "groq": bool(setting("GROQ_API_KEY")),
        "supabase_url": bool(setting("SUPABASE_URL")),
        "supabase_publishable_key": bool(setting("SUPABASE_PUBLISHABLE_KEY") or setting("SUPABASE_ANON_KEY")),
        "supabase_secret_key": bool(setting("SUPABASE_SECRET_KEY") or setting("SUPABASE_SERVICE_ROLE_KEY")),
    }
