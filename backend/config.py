from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    APP_NAME: str = "Library Management System API"
    APP_VERSION: str = "1.0.0"

    DATABASE_URL: str = "sqlite:///./library.db"

    SECRET_KEY: str = "super-secret-dev-key-change-in-production-32bytes-min"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 120

    BORROWING_PERIOD_DAYS: int = 14
    FINE_PER_OVERDUE_DAY: float = 50.0  # Rs. per day

    CORS_ORIGINS: list[str] = ["*"]


settings = Settings()
