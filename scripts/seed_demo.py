import shutil
import os
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import select

from app.config import settings
from app.database import SessionLocal
from app.models import User
from scripts.load_all import load_all_data


def seed_demo() -> None:
    if os.getenv("APP_ENV", "development").casefold() == "production":
        required = ("SEED_ADMIN_PASSWORD", "SEED_HR_PASSWORD", "SEED_EMPLOYEE_PASSWORD", "SECRET_KEY")
        missing = [name for name in required if not os.getenv(name)]
        if missing:
            raise RuntimeError(f"Production seed requires environment variables: {', '.join(missing)}")
    command.upgrade(Config("alembic.ini"), "head")
    ledger_path = Path(settings.ledger_db_path)
    if not ledger_path.exists():
        ledger_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(Path("data/ledgerforge_demo.db"), ledger_path)
    with SessionLocal() as db:
        already_seeded = db.scalar(select(User.user_id).limit(1)) is not None
    if not already_seeded:
        load_all_data()


if __name__ == "__main__":
    seed_demo()
