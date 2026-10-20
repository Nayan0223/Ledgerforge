"""Seed script for LedgerForge.
Calls the safe transactional data loader.
Usage:
    python -m scripts.seed_example
"""

from scripts.load_all import load_all_data


def main():
    load_all_data()


if __name__ == "__main__":
    main()
