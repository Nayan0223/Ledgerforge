"""Export the live SQLite accounting ledger into verify_ledgerforge.py format."""

import argparse
import sqlite3
from pathlib import Path

from app.config import settings
from verify_ledgerforge import export_ledger


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("03_Data/live_ledger_export"))
    args = parser.parse_args()
    ledger_path = Path(settings.ledger_db_path)
    if not ledger_path.is_file():
        parser.error(f"Ledger database was not found at configured LEDGER_DB_PATH: {ledger_path}")
    with sqlite3.connect(ledger_path) as connection:
        counts = export_ledger(connection, args.output)
    print(f"Exported live ledger tables to {args.output}: {counts}")


if __name__ == "__main__":
    main()
