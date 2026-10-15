import sqlite3
from getpass import getpass
from datetime import datetime, timezone
from contextlib import closing

from auth import hash_password
from sqlite_db import get_connection, initialize_database


def seed_admin():

    # Initialize database tables
    initialize_database()

    with closing(get_connection()) as conn:

        # Only bootstrap an empty database
        count = conn.execute(
            "SELECT COUNT(*) FROM users"
        ).fetchone()[0]

        if count > 0:
            print("Database already contains users. Initial setup skipped.")
            return

        # Collect administrator credentials
        username = input("Admin username: ").strip()
        password = getpass("Admin password: ")
        confirm = getpass("Confirm password: ")

        if not username or len(password) < 12:
            print("Username required and password must be at least 12 characters.")
            return

        if password != confirm:
            print("Passwords do not match.")
            return

        # Hash password
        hashed_password = hash_password(password)

        # Generate timestamps
        now = datetime.now(timezone.utc).isoformat()

        # Insert administrator account
        with conn:
            conn.execute(
                """
                INSERT INTO users
                (username, password_hash, role, is_active, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (username, hashed_password, "admin", 1, now, now)
            )

        print("Administrator account created successfully!")


if __name__ == "__main__":
    seed_admin()