import os
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    PROJECT_NAME: str = "Payments Engine"
    API_V1_STR: str = "/api/v1"
    DEBUG: bool = True
    DATABASE_URL: str = "sqlite+aiosqlite:///./payments.db"
    DATABASE_ENVIRONMENT: str = "SQLITE"
    
    # Fernet key (32 url-safe base64-encoded bytes)
    ENCRYPTION_KEY: str = "GBY6pAOYUJPflPl06kY-oq1BBeJrZOl2fX0VNRg7WcU="

    # Admin Dashboard Authentication
    ADMIN_EMAILS: str = "admin@example.com,owner@example.com,knyaswanth2001@gmail.com"
    JWT_SECRET_KEY: str = "pe-super-secret-admin-jwt-key-change-in-production-2026"
    JWT_EXPIRE_HOURS: int = 24

    @property
    def admin_emails_set(self) -> set[str]:
        return {email.strip().lower() for email in self.ADMIN_EMAILS.split(",") if email.strip()}

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

settings = Settings()
