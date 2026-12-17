"""Initialize JobShield database tables (supports SQLite and MySQL via DATABASE_URL)."""

from config import DATABASE_URL
from database.connection import init_db


def main() -> None:
    safe_target = DATABASE_URL.split("@")[-1] if "@" in DATABASE_URL else DATABASE_URL
    print(f"Initializing JobShield database schema on: {safe_target}")
    init_db()
    print("Database tables verified and ready.")


if __name__ == "__main__":
    main()
