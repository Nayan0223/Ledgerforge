from datetime import date

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "sqlite:///./ledgerforge.db"
    data_dir: str = "data/csv"
    payroll_data_dir: str = "data/csv"
    invoice_data_dir: str = "data/csv"
    ledger_db_path: str = "data/ledgerforge_demo.db"
    # Must be supplied through SECRET_KEY; an ephemeral fallback makes tokens
    # unpredictable across workers and can hide a broken production setup.
    secret_key: str = ""
    cookie_secure: bool = False
    app_env: str = "development"
    payroll_csv_cache: bool = True
    demo_today: date = date(2026, 9, 30)

    @field_validator("database_url")
    @classmethod
    def _use_psycopg2(cls, value: str) -> str:
        # Managed hosts (Render, Heroku) hand out bare "postgresql://" URLs.
        # SQLAlchemy 2.1 resolves those to the psycopg (v3) driver, but this
        # project ships psycopg2, so pin the driver explicitly.
        if value.startswith("postgres://"):
            value = "postgresql://" + value[len("postgres://"):]
        if value.startswith("postgresql://"):
            value = "postgresql+psycopg2://" + value[len("postgresql://"):]
        return value

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
