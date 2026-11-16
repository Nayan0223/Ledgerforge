import shutil
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import select

from app.config import settings
from app.database import SessionLocal
from app.models import User
from scripts.load_all import load_all_data


def seed_demo() -> None:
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
