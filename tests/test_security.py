from pathlib import Path
import subprocess

import pytest

from services.authentication import VerifiedPlayer, is_verified_player
from services.database import PlayerStore

ROOT = Path(__file__).resolve().parents[1]


def test_forged_verified_identity_is_rejected_before_database_access():
    forged = VerifiedPlayer(user_id="00000000-0000-0000-0000-000000000000")
    assert not is_verified_player(forged)
    with pytest.raises(PermissionError):
        PlayerStore(forged, client=object())


def test_schema_enforces_rls_owner_reads_and_restricted_atomic_write():
    sql = (ROOT / "database" / "schema.sql").read_text(encoding="utf-8").lower()
    assert sql.count("enable row level security") >= 7
    assert "using ((select auth.uid()) = player_id)" in sql
    assert "to service_role" in sql
    assert "revoke all on function public.save_agent_turn" in sql
    assert "grant execute on function public.reset_player_game_data(uuid) to service_role" in sql
    assert "unique (turn_id, role)" in sql


def test_repo_has_no_real_service_secrets_in_example_configuration():
    for name in (".env.example", ".streamlit/secrets.example.toml"):
        text = (ROOT / name).read_text(encoding="utf-8").lower()
        assert "service_role_key=ey" not in text
        assert "gsk_" not in text
        assert "eyj" not in text
    secret_file = ".streamlit/secrets.toml"
    ignored = subprocess.run(["git", "check-ignore", "-q", secret_file], cwd=ROOT, check=False).returncode == 0
    tracked = subprocess.run(["git", "ls-files", "--error-unmatch", secret_file], cwd=ROOT, capture_output=True, check=False).returncode == 0
    assert ignored and not tracked
