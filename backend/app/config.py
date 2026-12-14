from __future__ import annotations
import os
from dataclasses import dataclass
from functools import lru_cache
from dotenv import load_dotenv

load_dotenv()

class ConfigError(RuntimeError):
    pass

@dataclass(frozen=True)
class Settings:
    database_url: str
    jwt_secret: str
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 1440
    cors_origins: tuple[str, ...] = ()
    app_env: str = "development"
    app_version: str = "0.1.0"
    app_commit: str = "local"
    seed_demo_password: str = "DemoPass!123"
    seed_reference_now: str = "2026-12-11T09:00:00Z"

    @property
    def llm_configured(self) -> bool:
        return bool(os.getenv("GROQ_API_KEY", "").strip())

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() in ("production", "prod")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    db = os.getenv("DATABASE_URL", "").strip()
    secret = os.getenv("JWT_SECRET", "").strip()
    missing = []
    if not db:
        missing.append("DATABASE_URL")
    if not secret:
        missing.append("JWT_SECRET")
    elif len(secret) < 32:
        raise ConfigError("JWT_SECRET must be at least 32 characters.")
    if missing:
        raise ConfigError(f"Missing required environment variable(s): {', '.join(missing)}. See backend/.env.example.")
    cors = tuple(o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",") if o.strip())
    return Settings(
        database_url=db,
        jwt_secret=secret,
        jwt_algorithm=os.getenv("JWT_ALGORITHM", "HS256").strip() or "HS256",
        access_token_expire_minutes=int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "1440")),
        cors_origins=cors,
        app_env=os.getenv("APP_ENV", "development").strip(),
        app_version=os.getenv("APP_VERSION", "0.1.0").strip(),
        app_commit=os.getenv("APP_COMMIT", "local").strip(),
        seed_demo_password=os.getenv("SEED_DEMO_PASSWORD", "DemoPass!123"),
        seed_reference_now=os.getenv("SEED_REFERENCE_NOW", "2026-12-11T09:00:00Z").strip(),
    )
