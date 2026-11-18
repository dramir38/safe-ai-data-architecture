# Initial administrator setup for the application.
# Creates the first administrator account in an empty user database.

from getpass import getpass
from datetime import datetime, timezone
from contextlib import closing

from auth import hash_password
from sqlite_db import get_connection, initialize_database


# Initialize the database and create the first administrator account.
def seed_admin():

    # Ensure the database and required tables exist before setup.
    initialize_database()

    with closing(get_connection()) as conn:

        # Only allow initial setup when no user accounts exist.
        # Additional accounts must be created through the application.
        count = conn.execute(
            "SELECT COUNT(*) FROM users"
        ).fetchone()[0]

        if count > 0:
            print("Database already contains users. Initial setup skipped.")
            return

        # Collect administrator credentials through the terminal.
        # Use getpass to prevent passwords from being displayed during input.
        username = input("Admin username: ").strip()
        password = getpass("Admin password: ")
        confirm = getpass("Confirm password: ")

        # Require a username and enforce the minimum password length.
        if not username or len(password) < 12:
            print("Username required and password must be at least 12 characters.")
            return

        # Verify password confirmation before creating the account.
        if password != confirm:
            print("Passwords do not match.")
            return

        # Hash the password before storing it in the database.
        hashed_password = hash_password(password)

        # Generate UTC timestamps for account creation and modification.
        now = datetime.now(timezone.utc).isoformat()

        # Create an active account with administrator privileges.
        # Use a parameterized query to prevent SQL injection.
        # Commit the transaction on success or roll it back on failure.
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


# Run initial administrator setup only when this script is executed directly.
if __name__ == "__main__":
    seed_admin()