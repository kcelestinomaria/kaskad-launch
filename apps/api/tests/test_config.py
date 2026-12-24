import pytest

from app.core.config import Settings, settings


@pytest.mark.parametrize("scheme", ["postgres", "postgresql", "postgresql+psycopg"])
def test_hosted_database_links_get_the_driver(scheme):
    url = Settings(_env_file=None, database_url=f"{scheme}://u:p@host/db?sslmode=require").database_url
    assert url == "postgresql+psycopg://u:p@host/db?sslmode=require"


def test_the_environment_beats_the_env_file(tmp_path, monkeypatch):
    (tmp_path / ".env").write_text("KASKAD_DATABASE_URL=postgresql://file/db\n")
    monkeypatch.setenv("KASKAD_DATABASE_URL", "postgresql://environment/db")
    assert Settings(_env_file=tmp_path / ".env").database_url == "postgresql+psycopg://environment/db"


def test_tests_never_use_the_working_database():
    assert settings().database_url.endswith("/kaskad_test")


def test_neon_functions_use_the_database_of_their_branch(monkeypatch):
    monkeypatch.delenv("KASKAD_DATABASE_URL", raising=False)
    monkeypatch.setenv("DATABASE_URL_UNPOOLED", "postgresql://branch/db")
    assert Settings(_env_file=None).database_url == "postgresql+psycopg://branch/db"
    monkeypatch.setenv("KASKAD_DATABASE_URL", "postgresql://chosen/db")
    assert Settings(_env_file=None).database_url == "postgresql+psycopg://chosen/db"
