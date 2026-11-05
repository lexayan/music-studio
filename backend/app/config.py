from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/music_studio"
    secret_key: str = "dev-secret-change-me"
    access_token_expire_minutes: int = 720
    cors_origins: str = "http://localhost:5173"
    # Studio local time zone: used for naive datetimes and for day/month grouping in reports.
    studio_timezone: str = "Europe/Moscow"
    # Working hours per day, the base for room utilization in reports.
    work_hours_per_day: int = 12
    # Online booking rules for the client portal.
    work_start_hour: int = 10
    work_end_hour: int = 22
    booking_horizon_days: int = 60
    booking_min_lead_hours: int = 2
    cancel_min_hours: int = 24
    max_open_online_bookings: int = 5

    @property
    def dsn(self) -> str:
        """libpq connection string (accepts the older SQLAlchemy-style 'postgresql+psycopg://' too)."""
        return self.database_url.replace("postgresql+psycopg://", "postgresql://", 1)

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
