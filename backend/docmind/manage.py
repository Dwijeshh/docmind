"""One-time local admin account bootstrap without committed credentials."""

import argparse
import getpass

from docmind import auth, db
from docmind.config import Settings


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["create-admin"])
    parser.add_argument("username")
    args = parser.parse_args()
    first = getpass.getpass("Admin password (12–128 characters): ")
    second = getpass.getpass("Confirm password: ")
    if first != second:
        raise SystemExit("Passwords did not match")
    settings = Settings.from_env()
    db.initialize_schema(settings.database_url)
    with db.connect(settings.database_url) as connection:
        user = auth.create_user(connection, args.username, first, ["admin"])
    print(f"Created admin account {user['external_subject']}")


if __name__ == "__main__":
    main()
