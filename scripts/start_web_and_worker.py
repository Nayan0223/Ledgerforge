"""Seed/migrate once, then supervise the API and its shared-volume queue worker."""

import os
import signal
import subprocess
import sys


children: list[subprocess.Popen] = []


def stop_children(_signum: int, _frame) -> None:
    for child in children:
        if child.poll() is None:
            child.terminate()


def main() -> int:
    signal.signal(signal.SIGTERM, stop_children)
    signal.signal(signal.SIGINT, stop_children)
    subprocess.run([sys.executable, "-m", "scripts.seed_demo"], check=True)
    port = os.getenv("PORT", "8000")
    children.append(subprocess.Popen([
        sys.executable, "-m", "celery", "-A", "app.celery_app:celery_app", "worker", "--loglevel=INFO", "--concurrency=1"
    ]))
    children.append(subprocess.Popen([
        sys.executable, "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", port
    ]))
    try:
        while True:
            for child in children:
                try:
                    code = child.wait(timeout=1)
                    return code
                except subprocess.TimeoutExpired:
                    continue
    finally:
        stop_children(signal.SIGTERM, None)
        for child in children:
            try:
                child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()


if __name__ == "__main__":
    raise SystemExit(main())
