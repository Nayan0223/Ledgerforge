from datetime import date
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

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
