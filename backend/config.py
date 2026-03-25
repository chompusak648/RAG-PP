import os
from dataclasses import dataclass, field
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse


def _csv_env(name: str) -> list[str]:
    raw = os.getenv(name, "")
    return [item.strip() for item in raw.split(",") if item.strip()]


def _normalize_database_url() -> str:
    raw = os.getenv(
        "DATABASE_URL",
        "postgresql+psycopg2://app:app@localhost:5432/ragdb",
    ).strip()

    if raw.startswith("postgres://"):
        raw = f"postgresql://{raw[len('postgres://'):]}"

    if raw.startswith("postgresql://"):
        raw = f"postgresql+psycopg2://{raw[len('postgresql://'):]}"

    parsed = urlparse(raw)
    hostname = (parsed.hostname or "").lower()
    is_local = hostname in {"", "localhost", "127.0.0.1", "db"}

    if is_local:
        return raw

    query = dict(parse_qsl(parsed.query, keep_blank_values=True))
    query.setdefault("sslmode", os.getenv("DB_SSLMODE", "require"))
    return urlunparse(parsed._replace(query=urlencode(query)))


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str = field(default_factory=lambda: os.getenv("GEMINI_API_KEY", ""))
    db_url: str = field(default_factory=_normalize_database_url)
    embedding_model: str = field(
        default_factory=lambda: os.getenv("EMBED_MODEL", "gemini-embedding-001")
    )
    chat_model: str = field(
        default_factory=lambda: os.getenv("CHAT_MODEL", "gemini-2.5-flash")
    )
    embed_dim: int = field(
        default_factory=lambda: int(os.getenv("EMBED_DIM", "768"))
    )
    top_k: int = field(default_factory=lambda: int(os.getenv("TOP_K", "5")))
    cors_origins: list[str] = field(default_factory=lambda: _csv_env("CORS_ORIGINS"))
    upload_dir: str = field(default_factory=lambda: os.getenv("UPLOAD_DIR", "uploads"))

    # SQL RAG safety
    allowed_tables: list = field(
        default_factory=lambda: [
            "customers",
            "products",
            "orders",
            "order_items",
            "students",
            "courses",
            "enrollments",
            "sales_summary",
            "top_products",
            "student_summary",
            "applicants",
            "ce_teachers",
            "ce_students",
        ]
    )


settings = Settings()


def require_gemini_api_key() -> str:
    api_key = settings.gemini_api_key.strip()
    if not api_key:
        raise RuntimeError(
            "GEMINI_API_KEY is not configured. Set it in the Render environment variables."
        )
    return api_key
