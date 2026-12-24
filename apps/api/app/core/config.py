from functools import lru_cache
from pathlib import Path

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def _data() -> Path:
    """The nearest `data` folder above this file: the repository root in development, /srv in the container."""
    here = Path(__file__).resolve()
    return next((p / "data" for p in here.parents if (p / "data" / "geo").is_dir()), here.parent / "data")


class Settings(BaseSettings):
    # The same .env at the repository root that Docker Compose reads, then one in the working directory.
    model_config = SettingsConfigDict(env_prefix="KASKAD_", env_file=(_data().parent / ".env", ".env"), extra="ignore",
                                      populate_by_name=True)

    # Neon gives its functions the direct link of the branch they run on. Ingestion holds a session lock, so a pooled one will not do.
    database_url: str = Field("postgresql+psycopg://kaskad:kaskad-local@127.0.0.1:5439/kaskad",
                              validation_alias=AliasChoices("KASKAD_DATABASE_URL", "DATABASE_URL_UNPOOLED"))
    redis_url: str = "redis://127.0.0.1:6389/0"
    data_dir: Path = _data()
    # Required for operator endpoints (triggering ingestion). Empty means those endpoints are switched off.
    admin_token: str = ""
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    rate_limit_per_minute: int = 300
    trust_proxy: bool = False
    # When set, only the proxy that sends this value in X-Proxy-Secret may call the API. /api/live stays open.
    proxy_secret: str = ""
    # Turn on only on Neon Functions, which removes X-Neon-* headers from outside requests. Anywhere else they can be forged.
    neon_triggers: bool = False
    # Neon Auth's address. Set, private work needs an account; empty, it belongs to the browser. Neon provides it to its functions.
    auth_url: str = Field("", validation_alias=AliasChoices("KASKAD_AUTH_URL", "NEON_AUTH_BASE_URL"))
    # Where waitlist entries are sent, through resend.com. Without these they are only stored.
    resend_api_key: str = ""
    waitlist_to: str = ""
    mail_from: str = "Kaskad <waitlist@kaskad.cc>"
    nvd_api_key: str = ""
    user_agent: str = "kaskad-ingest/0.1 (open-source feed reader)"
    # Optional language model. Any server with an OpenAI-style /chat/completions endpoint and tool calling.
    ai_base_url: str = ""
    ai_api_key: str = ""
    ai_model: str = ""
    retention_days_audit: int = 180

    @field_validator("database_url")
    @classmethod
    def _driver(cls, url: str) -> str:
        """Hosted databases hand out postgres:// or postgresql:// links. SQLAlchemy needs the driver named."""
        scheme, sep, rest = url.partition("://")
        return f"postgresql+psycopg://{rest}" if sep and scheme in {"postgres", "postgresql"} else url

    @property
    def ai_enabled(self) -> bool:
        return bool(self.ai_base_url and self.ai_model)


@lru_cache
def settings() -> Settings:
    return Settings()
