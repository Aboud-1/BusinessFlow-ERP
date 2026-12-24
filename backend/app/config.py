from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: str
    migration_database_url: str = ""
    test_database_url: str = ""
    jwt_secret: str
    access_token_minutes: int = 15
    refresh_token_days: int = 7
    admin_email: str = "admin@businessflow.local"
    admin_password: str
    demo_mode: bool = False
    environment: str = "development"
    base_currency: str = "USD"
    # CORS: comma-separated exact origins. The regex is optional and meant for development only.
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    cors_origin_regex: str = ""
    # None -> Secure cookie only in production.
    cookie_secure: bool | None = None
    login_max_failures_per_account: int = 10
    login_max_failures_per_ip: int = 50
    login_window_seconds: int = 300

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"

    @property
    def secure_cookie(self) -> bool:
        return self.is_production if self.cookie_secure is None else self.cookie_secure

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @model_validator(mode="after")
    def _production_guard(self):
        if len(self.jwt_secret) < 32 and self.is_production:
            raise ValueError("JWT_SECRET must be at least 32 characters in production")
        if self.is_production:
            if self.demo_mode:
                raise ValueError("DEMO_MODE must be false in production")
            if len(self.admin_password) < 12:
                raise ValueError("ADMIN_PASSWORD must be at least 12 characters in production")
            if self.cors_origin_regex:
                raise ValueError("CORS_ORIGIN_REGEX is not allowed in production; list exact origins in CORS_ORIGINS")
            if self.cookie_secure is False:
                raise ValueError("COOKIE_SECURE cannot be false in production")
        return self

settings = Settings()
