from datetime import date

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "sqlite:///./ledgerforge.db"
    data_dir: str = "data/csv"
    payroll_data_dir: str = "03_Data/csv"
    secret_key: str = "dev-only-change-me"
    demo_today: date = date(2026, 9, 30)

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
