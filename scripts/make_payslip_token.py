import argparse
from datetime import datetime, timedelta, timezone

from jose import jwt

from app.config import settings


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("employee_id")
    parser.add_argument("--role", choices=("employee", "HR"), default="employee")
    parser.add_argument("--minutes", type=int, default=15)
    arguments = parser.parse_args()
    if arguments.minutes < 1 or arguments.minutes > 60:
        parser.error("minutes must be between 1 and 60")
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=arguments.minutes)
    token = jwt.encode(
        {"sub": arguments.employee_id, "role": arguments.role, "exp": expires_at},
        settings.secret_key,
        algorithm="HS256",
    )
    print(token)


if __name__ == "__main__":
    main()
