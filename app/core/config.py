import os
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    PROJECT_NAME: str = "Payments Engine"
    API_V1_STR: str = "/api/v1"
    DEBUG: bool = True
    DATABASE_URL: str = "sqlite+aiosqlite:///./payments.db"
    
    # Fernet key (32 url-safe base64-encoded bytes)
    ENCRYPTION_KEY: str = "GBY6pAOYUJPflPl06kY-oq1BBeJrZOl2fX0VNRg7WcU="

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

settings = Settings()
