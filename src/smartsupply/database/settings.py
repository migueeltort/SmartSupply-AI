"""Read local configuration without constructing a URL string containing secrets."""

from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL, Engine, create_engine


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="SS_", env_file=".env", extra="ignore", hide_input_in_errors=True
    )
    db_host: Literal["127.0.0.1", "localhost", "::1", "db"] = "127.0.0.1"
    db_port: int = Field(default=55432, ge=1, le=65535)
    db_name: str = Field(default="smartsupply_dev", pattern=r"^smartsupply_[a-z0-9_]+$")
    db_user: str = "smartsupply"
    db_password: SecretStr = Field(min_length=1)
    db_timeout: int = Field(default=5, ge=1, le=30)
    statement_ms: int = Field(default=15000, ge=100, le=120000)
    snapshot: Literal["demo", "uci-v2"] = "demo"
    origin: str | None = None


def connect(cfg: Settings) -> Engine:
    url = URL.create(
        "postgresql+psycopg",
        username=cfg.db_user,
        password=cfg.db_password.get_secret_value(),
        host=cfg.db_host,
        port=cfg.db_port,
        database=cfg.db_name,
    )
    return create_engine(
        url,
        hide_parameters=True,
        pool_pre_ping=True,
        pool_size=4,
        max_overflow=2,
        pool_timeout=cfg.db_timeout,
        connect_args={
            "connect_timeout": cfg.db_timeout,
            "options": f"-c statement_timeout={cfg.statement_ms} -c timezone=UTC",
        },
    )
