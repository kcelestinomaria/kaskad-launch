"""Tests run against a real PostgreSQL database, created fresh as `kaskad_test` and never the working one."""

import os

import psycopg
import pytest

BASE = os.environ.get("KASKAD_TEST_SERVER", "postgresql://kaskad:kaskad-local@127.0.0.1:5439")
os.environ["KASKAD_DATABASE_URL"] = BASE.replace("postgresql://", "postgresql+psycopg://") + "/kaskad_test"
os.environ["KASKAD_ADMIN_TOKEN"] = "operator-secret"
os.environ["KASKAD_AUTH_URL"] = ""
os.environ["KASKAD_RATE_LIMIT_PER_MINUTE"] = "100000"
for name in ("BASE_URL", "API_KEY", "MODEL"):
    os.environ[f"KASKAD_AI_{name}"] = ""

from tests import samples  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def database():
    with psycopg.connect(BASE + "/postgres", autocommit=True) as c:
        c.execute("DROP DATABASE IF EXISTS kaskad_test WITH (FORCE)")
        c.execute("CREATE DATABASE kaskad_test")
    from alembic.config import Config

    from alembic import command

    here = os.path.dirname(os.path.dirname(__file__))
    cfg = Config(os.path.join(here, "alembic.ini"))
    cfg.set_main_option("script_location", os.path.join(here, "alembic"))
    command.upgrade(cfg, "head")
    from app.core.db import SessionLocal, engine
    from app.ingestion import store

    with SessionLocal() as db:
        for adapter, items in samples.everything():
            store.upsert_source(db, adapter.info)
            store.write(db, adapter.info.id, [r for i in items for r in adapter.parse_one(i)])
        from app.ingestion.base import SourceInfo
        store.upsert_source(db, SourceInfo("kaskad", "KASKAD analysis", "https://example.org/", "", "Apache-2.0", 24))
        db.commit()
    yield
    engine.dispose()


@pytest.fixture
def db(database):
    from app.core.db import SessionLocal

    with SessionLocal() as s:
        yield s
        s.rollback()


@pytest.fixture(scope="session")
def api(database):
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as c:
        yield c


@pytest.fixture
def find(db):
    """Look an entity up by type and exact name."""
    from sqlalchemy import select

    from app.models import Entity

    return lambda type_, name: db.scalars(select(Entity).where(Entity.type == type_, Entity.name == name)).one()
