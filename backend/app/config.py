# ─────────────────────────────────────────────────────────────────
# MRIP - Application Configuration
# Loads settings from .env via python-dotenv
# ─────────────────────────────────────────────────────────────────

import os
from dotenv import load_dotenv

load_dotenv()


class Settings:
    """Application settings loaded from environment variables."""

    # Database
    DB_HOST: str = os.getenv("DB_HOST", "localhost")
    DB_PORT: int = int(os.getenv("DB_PORT", "5432"))
    DB_NAME: str = os.getenv("DB_NAME", "mrip_db")
    DB_USER: str = os.getenv("DB_USER", "mrip_user")
    DB_PASSWORD: str = os.getenv("DB_PASSWORD", "mrip_secret_123")

    # Backend
    BACKEND_HOST: str = os.getenv("BACKEND_HOST", "0.0.0.0")
    BACKEND_PORT: int = int(os.getenv("BACKEND_PORT", "8000"))
    DEBUG: bool = os.getenv("DEBUG", "True").lower() == "true"

    # JWT Authentication
    SECRET_KEY: str = os.getenv("SECRET_KEY", "mrip-dev-secret-key-change-in-production")
    JWT_ALGORITHM: str = os.getenv("JWT_ALGORITHM", "HS256")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))

    # Groq LLM API Settings
    GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
    GROQ_MODEL: str = os.getenv("GROQ_MODEL", "deepseek-r1-distill-qwen-32b")

    # SAP Integration Settings
    SAP_MODE: str = os.getenv("SAP_MODE", "MOCK").upper()  # "MOCK" or "REALTIME"
    SAP_BASE_URL: str = os.getenv("SAP_BASE_URL", "https://sandbox.api.sap.com/s4hanaop/sap/opu/odata/sap/")
    SAP_CLIENT: str = os.getenv("SAP_CLIENT", "100")
    SAP_USERNAME: str = os.getenv("SAP_USERNAME", "")
    SAP_PASSWORD: str = os.getenv("SAP_PASSWORD", "")
    SAP_API_KEY: str = os.getenv("SAP_API_KEY", "")

    # Neo4j Graph Database Settings
    # Env keys match the Neo4j Aura credentials file (NEO4J_URI / NEO4J_USERNAME /
    # NEO4J_PASSWORD / NEO4J_DATABASE) so the downloaded .env works unmodified.
    # NEO4J_ENABLED is app-level config, not an Aura key, and defaults to on.
    NEO4J_ENABLED: bool = os.getenv("NEO4J_ENABLED", "True").lower() == "true"
    NEO4J_URI: str = os.getenv("NEO4J_URI", "neo4j+s://localhost:7687")
    NEO4J_USER: str = os.getenv("NEO4J_USERNAME") or os.getenv("NEO4J_USER", "neo4j")
    NEO4J_PASSWORD: str = os.getenv("NEO4J_PASSWORD", "")
    NEO4J_DATABASE: str = os.getenv("NEO4J_DATABASE", "neo4j")
    NEO4J_CONNECTION_TIMEOUT: int = int(os.getenv("NEO4J_CONNECTION_TIMEOUT", "10"))   # seconds
    NEO4J_QUERY_TIMEOUT: int = int(os.getenv("NEO4J_QUERY_TIMEOUT", "30"))             # seconds
    NEO4J_MAX_POOL_SIZE: int = int(os.getenv("NEO4J_MAX_POOL_SIZE", "20"))
    NEO4J_CONNECTION_RETRIES: int = int(os.getenv("NEO4J_CONNECTION_RETRIES", "3"))

    @property
    def DATABASE_URL(self) -> str:
        return (
            f"postgresql://{self.DB_USER}:{self.DB_PASSWORD}"
            f"@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"
        )


def get_settings() -> Settings:
    """Return settings instance."""
    return Settings()
