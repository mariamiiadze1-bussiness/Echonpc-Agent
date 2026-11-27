from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from supabase import Client, create_client

from services.configuration import setting


class AuthenticationError(RuntimeError):
    """Safe authentication error that never contains credentials or provider payloads."""


_IDENTITY_ISSUER = object()


@dataclass(frozen=True)
class AuthTokens:
    access_token: str
    refresh_token: str

    def as_dict(self) -> dict[str, str]:
        return {"access_token": self.access_token, "refresh_token": self.refresh_token}


@dataclass(frozen=True)
class VerifiedPlayer:
    user_id: str
    email: str | None = None
    _issuer: object = field(repr=False, compare=False, default=None)


def is_verified_player(player: object) -> bool:
    return isinstance(player, VerifiedPlayer) and player._issuer is _IDENTITY_ISSUER


def _auth_client() -> Client:
    url = setting("SUPABASE_URL")
    key = setting("SUPABASE_PUBLISHABLE_KEY") or setting("SUPABASE_ANON_KEY")
    if not url or not key:
        raise AuthenticationError("Supabase Auth is not configured. Set the Supabase URL and publishable key in Streamlit secrets.")
    try:
        return create_client(url, key)
    except Exception as exc:
        raise AuthenticationError("Supabase Auth could not be initialized. Check the server configuration.") from exc


def _tokens_from_session(session: Any) -> AuthTokens | None:
    if not session or not getattr(session, "access_token", None) or not getattr(session, "refresh_token", None):
        return None
    return AuthTokens(access_token=session.access_token, refresh_token=session.refresh_token)


def sign_up(email: str, password: str) -> AuthTokens | None:
    clean_email = email.strip().lower()
    if len(clean_email) > 254 or "@" not in clean_email:
        raise AuthenticationError("Enter a valid email address.")
    if len(password) < 12:
        raise AuthenticationError("Choose a password with at least 12 characters.")
    if len(password.encode("utf-8")) > 72:
        raise AuthenticationError("Choose a password no longer than 72 UTF-8 bytes.")
    client = _auth_client()
    try:
        response = client.auth.sign_up({"email": clean_email, "password": password})
        return _tokens_from_session(getattr(response, "session", None))
    except Exception as exc:
        raise AuthenticationError(_auth_error_message(exc)) from exc


def sign_in(email: str, password: str) -> AuthTokens:
    clean_email = email.strip().lower()
    if not clean_email or not password:
        raise AuthenticationError("Enter your email and password.")
    client = _auth_client()
    try:
        response = client.auth.sign_in_with_password({"email": clean_email, "password": password})
        tokens = _tokens_from_session(getattr(response, "session", None))
        if tokens is None:
            raise AuthenticationError("Sign-in succeeded without an active session. Check email confirmation settings and try again.")
        return tokens
    except AuthenticationError:
        raise
    except Exception as exc:
        raise AuthenticationError(_auth_error_message(exc)) from exc


def verify_session(raw_tokens: dict[str, str]) -> tuple[VerifiedPlayer, AuthTokens]:
    access = str(raw_tokens.get("access_token", ""))
    refresh = str(raw_tokens.get("refresh_token", ""))
    if not access or not refresh or len(access) > 12000 or len(refresh) > 12000:
        raise AuthenticationError("Your sign-in session expired. Please sign in again.")
    client = _auth_client()
    try:
        response = client.auth.set_session(access, refresh)
        tokens = _tokens_from_session(getattr(response, "session", None))
        if tokens is None:
            tokens = AuthTokens(access, refresh)
        user_response = client.auth.get_user(tokens.access_token)
        user = getattr(user_response, "user", None) if user_response else None
        if not user or not getattr(user, "id", None):
            raise AuthenticationError("Your sign-in session could not be verified. Please sign in again.")
        return VerifiedPlayer(user_id=str(user.id), email=getattr(user, "email", None), _issuer=_IDENTITY_ISSUER), tokens
    except AuthenticationError:
        raise
    except Exception as exc:
        raise AuthenticationError("Your sign-in session is invalid or expired. Please sign in again.") from exc


def sign_out(raw_tokens: dict[str, str] | None) -> None:
    if not raw_tokens:
        return
    try:
        client = _auth_client()
        response = client.auth.set_session(raw_tokens.get("access_token", ""), raw_tokens.get("refresh_token", ""))
        session = _tokens_from_session(getattr(response, "session", None))
        if session:
            client.auth.sign_out(options={"scope": "local"})
    except Exception:
        # Local logout still clears the app session; provider state is not shown to the user.
        return


def _auth_error_message(exc: Exception) -> str:
    message = str(getattr(exc, "message", "") or exc).casefold()
    if "already registered" in message or "already been registered" in message:
        return "An account may already exist for that email. Try signing in or use password recovery in Supabase Auth."
    if "invalid login" in message or "invalid credentials" in message:
        return "Email or password was not accepted. Check them and try again."
    if "email not confirmed" in message or "not confirmed" in message:
        return "Confirm your email using the message Supabase sent, then sign in."
    if "password" in message and ("weak" in message or "least" in message):
        return "Supabase rejected that password. Use a longer password and try again."
    if "rate limit" in message or "too many requests" in message:
        return "Supabase Auth is temporarily rate limited. Wait a few minutes and try again."
    return "Authentication failed. Check the email, password and Supabase Auth configuration."
