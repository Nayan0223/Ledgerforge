"""Create a PostgreSQL + accounting-ledger backup and verify a fresh restore."""

import argparse
import json
import re
import shutil
import sqlite3
import subprocess
from pathlib import Path


def compose(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["docker", "compose", *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=True,
    )


def container_setting(name: str) -> str:
    result = compose("exec", "-T", "db", "printenv", name)
    return result.stdout.decode().strip()


def postgres_table_counts(database: str, user: str) -> dict[str, int]:
    result = compose(
        "exec", "-T", "db", "psql", "-U", user, "-d", database, "-Atc",
        "SELECT tablename FROM pg_tables WHERE schemaname = 'public' ORDER BY tablename",
    )
    names = [name for name in result.stdout.decode().splitlines() if name]
    counts = {}
    for name in names:
        if not re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_]*", name):
            raise ValueError(f"Unexpected PostgreSQL table name: {name!r}")
        count = compose(
            "exec", "-T", "db", "psql", "-U", user, "-d", database, "-Atc",
            f'SELECT count(*) FROM public."{name}"',
        )
        counts[name] = int(count.stdout.decode().strip())
    return counts


def ledger_table_counts(path: Path) -> dict[str, int]:
    with sqlite3.connect(path) as db:
        names = [row[0] for row in db.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        )]
        return {name: int(db.execute(f'SELECT count(*) FROM "{name}"').fetchone()[0]) for name in names}


def create_backup(destination: Path) -> None:
    destination = destination.resolve()
    destination.mkdir(parents=True, exist_ok=False)
    user = container_setting("POSTGRES_USER")
    database = container_setting("POSTGRES_DB")
    dump_path = destination / "postgres.dump"
    with dump_path.open("wb") as dump:
        subprocess.run(
            ["docker", "compose", "exec", "-T", "db", "pg_dump", "-U", user, "-d", database, "--format=custom"],
            stdout=dump,
            check=True,
        )
    ledger_path = destination / "ledger.sqlite"
    compose("cp", "api:/var/lib/ledgerforge/ledgerforge_ledger.db", str(ledger_path))
    manifest = {
        "source_database": database,
        "postgres_tables": postgres_table_counts(database, user),
        "ledger_tables": ledger_table_counts(ledger_path),
    }
    (destination / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Backup created at {destination}")
    print(f"PostgreSQL tables: {len(manifest['postgres_tables'])}; SQLite ledger tables: {len(manifest['ledger_tables'])}")


def verify_restore(source: Path, database: str) -> None:
    source = source.resolve()
    manifest = json.loads((source / "manifest.json").read_text(encoding="utf-8"))
    user = container_setting("POSTGRES_USER")
    if not re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_]*", database):
        raise ValueError("Restore database name must be a simple SQL identifier")
    compose("exec", "-T", "db", "createdb", "-U", user, database)
    with (source / "postgres.dump").open("rb") as dump:
        subprocess.run(
            ["docker", "compose", "exec", "-T", "db", "pg_restore", "-U", user, "-d", database, "--no-owner", "--no-acl"],
            stdin=dump,
            check=True,
        )
    restored_postgres = postgres_table_counts(database, user)
    restored_ledger_path = source / "ledger_restored_check.sqlite"
    with sqlite3.connect(source / "ledger.sqlite") as source_ledger, sqlite3.connect(restored_ledger_path) as restored_ledger_db:
        source_ledger.backup(restored_ledger_db)
    restored_ledger = ledger_table_counts(restored_ledger_path)
    postgres_ok = restored_postgres == manifest["postgres_tables"]
    ledger_ok = restored_ledger == manifest["ledger_tables"]
    print(f"PostgreSQL restore into fresh database {database}: {'PASS' if postgres_ok else 'FAIL'}")
    print(f"SQLite ledger backup row-count check: {'PASS' if ledger_ok else 'FAIL'}")
    print(f"PostgreSQL tables compared: {len(restored_postgres)}; ledger tables compared: {len(restored_ledger)}")
    if not postgres_ok or not ledger_ok:
        raise SystemExit(1)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    backup = commands.add_parser("backup", help="Create a DB dump, SQLite ledger copy, and row-count manifest")
    backup.add_argument("destination", type=Path)
    restore = commands.add_parser("restore-check", help="Restore the archive into a new PostgreSQL database and compare counts")
    restore.add_argument("source", type=Path)
    restore.add_argument("--database", default="ledgerforge_restore_verify")
    args = parser.parse_args()
    if args.command == "backup":
        create_backup(args.destination)
    else:
        verify_restore(args.source, args.database)


if __name__ == "__main__":
    main()
