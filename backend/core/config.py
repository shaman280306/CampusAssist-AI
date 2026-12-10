import os
import secrets
from functools import lru_cache
from dotenv import load_dotenv, find_dotenv


def load_all_env():
    """Load environment variables from backend/.env, rag-chatbot/.env, or root .env."""
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    candidates = [
        os.path.join(base_dir, "backend", ".env"),
        os.path.join(base_dir, "rag-chatbot", ".env"),
        os.path.join(base_dir, ".env"),
    ]
    loaded = False
    for path in candidates:
        if os.path.exists(path):
            load_dotenv(dotenv_path=path, override=False)
            loaded = True
    if not loaded:
        found = find_dotenv(usecwd=True)
        if found:
            load_dotenv(dotenv_path=found, override=False)


load_all_env()


def _get_or_create_dev_secret(data_dir: str) -> str:
    """
    Returns JWT_SECRET_KEY from environment, or generates and persists a
    local development secret in backend/data/.jwt_secret so tokens stay valid
    across local restarts. Raises in production if JWT_SECRET_KEY is absent.
    """
    env_secret = os.getenv("JWT_SECRET_KEY", "").strip()
    if env_secret:
        return env_secret

    app_env = os.getenv("APP_ENV", "development").lower()
    if app_env == "production":
        raise RuntimeError("JWT_SECRET_KEY must be explicitly configured in production.")

    os.makedirs(data_dir, exist_ok=True)
    secret_file = os.path.join(data_dir, ".jwt_secret")
    if os.path.exists(secret_file):
        with open(secret_file, "r", encoding="utf-8") as f:
            val = f.read().strip()
            if val:
                return val

    generated = secrets.token_urlsafe(48)
    with open(secret_file, "w", encoding="utf-8") as f:
        f.write(generated)
    return generated


class Settings:
    PROJECT_NAME: str = "CampusAssist AI — The University Intelligence OS"
    API_V1_PREFIX: str = "/api/v1"
    VERSION: str = "2.0.0"

    BASE_DIR: str = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    BACKEND_DIR: str = os.path.join(BASE_DIR, "backend")
    LEGACY_RAG_DIR: str = os.path.join(BASE_DIR, "rag-chatbot")
    DATA_DIR: str = os.path.join(BACKEND_DIR, "data")
    PRIVATE_STORAGE_DIR: str = os.path.join(BACKEND_DIR, "storage", "private")
    CHROMA_DIR: str = os.path.join(LEGACY_RAG_DIR, "chroma_db")

    APP_ENV: str = os.getenv("APP_ENV", "development").lower()
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        f"sqlite:///{os.path.join(BACKEND_DIR, 'data', 'campusassist.db').replace(os.sep, '/')}",
    )

    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))
    REFRESH_TOKEN_EXPIRE_DAYS: int = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7"))
    SIGNED_URL_EXPIRE_SECONDS: int = int(os.getenv("SIGNED_URL_EXPIRE_SECONDS", "300"))

    # Groq & AI settings
    GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "").strip()
    GROQ_MODEL: str = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b").strip()

    # Optional external auth/storage configs
    SUPABASE_URL: str = os.getenv("SUPABASE_URL", "").strip()
    SUPABASE_JWT_SECRET: str = os.getenv("SUPABASE_JWT_SECRET", "").strip()
    STORAGE_PROVIDER: str = os.getenv("STORAGE_PROVIDER", "local").strip().lower()
    VECTOR_PROVIDER: str = os.getenv("VECTOR_PROVIDER", "chroma").strip().lower()

    # Limits & security
    MAX_UPLOAD_BYTES: int = int(os.getenv("MAX_UPLOAD_BYTES", str(25 * 1024 * 1024)))
    MAX_DOCS_PER_USER: int = int(os.getenv("MAX_DOCS_PER_USER", "100"))
    MAX_AI_REQUESTS_PER_HOUR: int = int(os.getenv("MAX_AI_REQUESTS_PER_HOUR", "120"))
    LIGHTWEIGHT_EMBEDDINGS: str = os.getenv("LIGHTWEIGHT_EMBEDDINGS", "").strip().lower()

    def __init__(self):
        os.makedirs(self.DATA_DIR, exist_ok=True)
        os.makedirs(self.PRIVATE_STORAGE_DIR, exist_ok=True)
        self.JWT_SECRET_KEY = _get_or_create_dev_secret(self.DATA_DIR)

        default_cors = (
            "http://localhost:3000,http://127.0.0.1:3000,"
            "http://localhost:3001,http://127.0.0.1:3001"
        )
        cors_raw = os.getenv("CORS_ORIGINS", default_cors)
        self.CORS_ORIGINS = [o.strip() for o in cors_raw.split(",") if o.strip() and o.strip() != "*"]

    @property
    def use_lightweight_ml(self) -> bool:
        """Avoid loading heavy PyTorch/Transformer models in constrained production runtimes."""
        flag = os.getenv("LIGHTWEIGHT_EMBEDDINGS", self.LIGHTWEIGHT_EMBEDDINGS).strip().lower()
        if flag in {"1", "true", "yes"}:
            return True
        if flag in {"0", "false", "no"}:
            return False
        return os.getenv("APP_ENV", self.APP_ENV).strip().lower() == "production"

    @property
    def is_groq_configured(self) -> bool:
        load_all_env()
        key = os.getenv("GROQ_API_KEY", self.GROQ_API_KEY).strip()
        return bool(key) and key not in {"your_new_api_key", "your_groq_api_key_here"}


@lru_cache()
def get_settings() -> Settings:
    return Settings()
