from types import SimpleNamespace

import pytest

from services import authentication
from services.authentication import AuthTokens, AuthenticationError


class FakeAuth:
    def __init__(self, signup_response=None, signin_response=None, error=None):
        self.signup_response = signup_response
        self.signin_response = signin_response
        self.error = error
        self.signup_args = None
        self.signin_args = None

    def sign_up(self, credentials):
        self.signup_args = credentials
        if self.error:
            raise self.error
        return self.signup_response

    def sign_in_with_password(self, credentials):
        self.signin_args = credentials
        if self.error:
            raise self.error
        return self.signin_response


def _session_response():
    session = SimpleNamespace(access_token="access-test", refresh_token="refresh-test")
    return SimpleNamespace(session=session)


def test_registration_calls_supabase_sign_up_and_processes_returned_session(monkeypatch):
    fake_auth = FakeAuth(signup_response=_session_response())
    monkeypatch.setattr(authentication, "_auth_client", lambda: SimpleNamespace(auth=fake_auth))

    tokens = authentication.sign_up(" PLAYER@example.com ", "long-enough-password")

    assert tokens == AuthTokens("access-test", "refresh-test")
    assert fake_auth.signup_args == {"email": "player@example.com", "password": "long-enough-password"}
    assert fake_auth.signin_args is None


def test_login_calls_supabase_sign_in_with_password(monkeypatch):
    fake_auth = FakeAuth(signin_response=_session_response())
    monkeypatch.setattr(authentication, "_auth_client", lambda: SimpleNamespace(auth=fake_auth))

    tokens = authentication.sign_in("PLAYER@example.com", "long-enough-password")

    assert tokens == AuthTokens("access-test", "refresh-test")
    assert fake_auth.signin_args == {"email": "player@example.com", "password": "long-enough-password"}
    assert fake_auth.signup_args is None


def test_registration_without_session_is_reported_as_no_session(monkeypatch):
    fake_auth = FakeAuth(signup_response=SimpleNamespace(session=None))
    monkeypatch.setattr(authentication, "_auth_client", lambda: SimpleNamespace(auth=fake_auth))

    assert authentication.sign_up("player@example.com", "long-enough-password") is None


def test_auth_diagnostics_include_provider_details_but_redact_sensitive_values(caplog):
    class ProviderError(Exception):
        message = (
            "Request for player@example.com rejected; password=private-password "
            "access_token=eyJabcdefghijk.eyJpayload.signature "
            "api_key=sb_secret_abcdefghijklmnopqrstuvwxyz"
        )
        code = "signup_hook_rejected"
        status = 422

    authentication._log_auth_failure("sign_up", ProviderError())

    log = caplog.text
    assert "sign_up" in log
    assert "status=422" in log
    assert "signup_hook_rejected" in log
    assert "rejected" in log
    assert "player@example.com" not in log
    assert "private-password" not in log
    assert "access_token=eyJ" not in log
    assert "sb_secret_abcdefghijklmnopqrstuvwxyz" not in log


@pytest.mark.parametrize(
    "key",
    [
        "sb_secret_test_secret_value",
        "eyJhbGciOiJub25lIn0.eyJyb2xlIjoic2VydmljZV9yb2xlIn0.signature",
    ],
)
def test_server_key_is_rejected_for_auth_client(key, monkeypatch):
    monkeypatch.setattr(authentication, "setting", lambda name: {
        "SUPABASE_URL": "https://project.supabase.co",
        "SUPABASE_PUBLISHABLE_KEY": key,
        "SUPABASE_ANON_KEY": "",
    }.get(name, ""))

    with pytest.raises(AuthenticationError, match="not its server secret"):
        authentication._auth_client()
