import os
import secrets
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")


class Config:
    APP_ENV = os.environ.get("APP_ENV", "development").lower()
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL", "sqlite:///construction_mgmt.db"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SECRET_KEY = os.environ.get("SECRET_KEY") or (
        None if APP_ENV == "production" else secrets.token_urlsafe(32)
    )
    LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO").upper()
    CORS_ORIGINS = [
        origin.strip()
        for origin in os.environ.get(
            "CORS_ORIGINS", "http://localhost:5173"
        ).split(",")
        if origin.strip()
    ]
    FRONTEND_URL = os.environ.get("FRONTEND_URL", "http://localhost:5173").rstrip("/")
    SMTP_HOST = os.environ.get("SMTP_HOST", "")
    SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
    SMTP_USERNAME = os.environ.get("SMTP_USERNAME", "")
    SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")
    SMTP_FROM_EMAIL = os.environ.get("SMTP_FROM_EMAIL", "")
    SMTP_USE_TLS = os.environ.get("SMTP_USE_TLS", "true").lower() in {
        "1", "true", "yes"
    }
    RATELIMIT_STORAGE_URI = os.environ.get(
        "RATELIMIT_STORAGE_URI", "memory://"
    )
    JWT_COOKIE_SECURE = os.environ.get("JWT_COOKIE_SECURE", "false").lower() in {
        "1", "true", "yes"
    }
    JWT_COOKIE_SAMESITE = os.environ.get("JWT_COOKIE_SAMESITE", "Lax")
    DOCUMENT_STORAGE_PROVIDER = os.environ.get(
        "DOCUMENT_STORAGE_PROVIDER", "local"
    ).lower()
    DOCUMENT_STORAGE_LOCAL_ROOT = os.environ.get(
        "DOCUMENT_STORAGE_LOCAL_ROOT", "instance/private_documents"
    )
    S3_ENDPOINT_URL = os.environ.get("S3_ENDPOINT_URL") or None
    S3_BUCKET = os.environ.get("S3_BUCKET") or None
    S3_ACCESS_KEY_ID = os.environ.get("S3_ACCESS_KEY_ID") or None
    S3_SECRET_ACCESS_KEY = os.environ.get("S3_SECRET_ACCESS_KEY") or None
    S3_REGION = os.environ.get("S3_REGION", "auto")
    DOCUMENT_URL_TTL_SECONDS = int(os.environ.get("DOCUMENT_URL_TTL_SECONDS", "300"))
    DOCUMENT_MAX_SIZE_BYTES = 10 * 1024 * 1024
    MAX_CONTENT_LENGTH = DOCUMENT_MAX_SIZE_BYTES + 1024 * 1024
