from functools import lru_cache

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
    env_file="backend/.env",
    extra="ignore"
)

    app_name: str = "OneHop API"
    environment: str = "development"

    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_db: str = "onehop_db"
    postgres_user: str = "onehop_user"
    postgres_password: SecretStr  # required: read from POSTGRES_PASSWORD

    jwt_secret: SecretStr  # required
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 15
    refresh_token_days: int = 30
    verify_token_hours: int = 24
    reset_token_minutes: int = 60

    frontend_origin: str = "http://localhost:3000"
    cookie_secure: bool = False
    refresh_cookie_name: str = "onehop_refresh"

    rate_limit_enabled: bool = True
    admin_emails: str = ""
    # If True, invitations sent to not-yet-registered emails are only attached to
    # the account after that email is verified (safer). If False, at signup.
    invite_link_requires_verified_email: bool = True

    nominatim_url: str = "https://nominatim.openstreetmap.org"
    osrm_url: str = "https://router.project-osrm.org"
    map_user_agent: str = "OneHop/0.1 (set MAP_USER_AGENT)"

    # Google OAuth (authorization-code flow). Leave empty to disable; see README for how to get these.
    google_client_id: str = ""
    google_client_secret: SecretStr = SecretStr("")
    google_redirect_uri: str = "http://localhost:8000/api/auth/google/callback"

    # Routing: driving uses OSRM_URL. Add OSRM_URL_WALKING / OSRM_URL_CYCLING only if you have a server for that profile.
    osrm_url_walking: str = ""
    osrm_url_cycling: str = ""
    http_timeout_seconds: float = 10.0

    ws_auth_timeout_seconds: float = 5.0
    ws_max_connections_per_user: int = 5

    dev_outbox_dir: str = "dev_outbox"  # EMAIL_MODE=console writes HTML emails here instead of logging them
    email_mode: str = "console"  # console | smtp
    email_from: str = "no-reply@onehop.local"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: SecretStr = SecretStr("")

    @model_validator(mode="after")
    def _safety(self):
        if len(self.jwt_secret.get_secret_value()) < 32:
            raise ValueError("JWT_SECRET must be at least 32 characters. Generate one: python -c \"import secrets; print(secrets.token_urlsafe(64))\"")
        if self.environment == "production":
            problems = []
            if not self.cookie_secure:
                problems.append("COOKIE_SECURE must be true")
            if not self.frontend_origin.startswith("https://"):
                problems.append("FRONTEND_ORIGIN must be https")
            if self.email_mode != "smtp":
                problems.append("EMAIL_MODE must be smtp")
            if problems:
                raise ValueError("Unsafe production configuration: " + "; ".join(problems))
        return self

    @property
    def google_configured(self) -> bool:
        return bool(self.google_client_id and self.google_client_secret.get_secret_value())

    @property
    def database_url(self) -> URL:
        # URL.create escapes special characters in the password safely.
        return URL.create(
            "postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )

    @property
    def admin_email_set(self) -> set[str]:
        return {e.strip().lower() for e in self.admin_emails.split(",") if e.strip()}


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
