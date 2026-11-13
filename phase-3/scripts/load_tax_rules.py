from pathlib import Path

from app.config import settings
from app.database import Base, SessionLocal, engine
from scripts.load_all import load_tax_configuration


def main() -> None:
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        count = load_tax_configuration(Path(settings.payroll_data_dir), db)
        db.commit()
    print(f"Loaded or refreshed {count} tax and statutory rule rows.")


if __name__ == "__main__":
    main()
