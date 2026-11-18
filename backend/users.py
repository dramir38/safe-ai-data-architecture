# User account management and database operations.
# Handles account creation, password updates, role assignments,
# account deactivation, reactivation, and user retrieval.
# Authentication and authorization are enforced by the backend endpoints.

import secrets
import string
import sqlite3
from datetime import datetime, timezone

from contextlib import closing
from sqlite_db import get_connection


# Generate a random temporary password for account creation or password reset.
def generate_password() -> str:

    # Include uppercase and lowercase letters, numbers, and special characters
    # in the available character pool.
    alphabet = string.ascii_letters + string.digits + string.punctuation

    # Use a cryptographically secure random generator to create
    # a 12-character password.
    return "".join(
        secrets.choice(alphabet)
        for _ in range(12)
    )


# Update the stored password hash for an active user account.
def change_password(username: str, password_hash: str) -> None:
    with closing(get_connection()) as conn:
        with conn:

            # Store the new password hash and clear the mandatory
            # password change requirement.
            cursor = conn.execute(
                """
                UPDATE users
                SET password_hash = ?,
                    must_change_password = 0,
                    updated_at = ?
                WHERE username = ? AND is_active = 1
                """,
                (
                    password_hash,
                    datetime.now(timezone.utc).isoformat(),
                    username
                )
            )

            # Reject password updates for nonexistent or inactive accounts.
            if cursor.rowcount == 0:
                raise ValueError("User not found or inactive.")


# Check whether a username belongs to an existing, active account.
def verify_user(username: str) -> bool:
    with closing(get_connection()) as conn:
        cursor = conn.execute(
            """
            SELECT 1 FROM users
            WHERE username = ? AND is_active = 1
            """,
            (username,)
        )

        return cursor.fetchone() is not None


# Retrieve the unique user ID associated with an active username.
# Return None if the account does not exist or is inactive.
def get_user_id(username: str) -> int | None:
    with closing(get_connection()) as conn:
        row = conn.execute(
            """
            SELECT user_id
            FROM users
            WHERE username = ? AND is_active = 1
            """,
            (username,)
        ).fetchone()

        return row["user_id"] if row else None


# Retrieve an active user's username using their unique user ID.
def get_user(user_id: int) -> str | None:
    with closing(get_connection()) as conn:
        cursor = conn.execute(
            """
            SELECT username FROM users
            WHERE user_id = ? AND is_active = 1
            """,
            (user_id,)
        )

        row = cursor.fetchone()

        if row is None:
            return None

        return row["username"]


# Retrieve the stored password hash for an active user.
# Password verification is performed separately by the authentication module.
def get_password_hash(username: str) -> str | None:
    with closing(get_connection()) as conn:
        cursor = conn.execute(
            """
            SELECT password_hash FROM users
            WHERE username = ? AND is_active = 1
            """,
            (username,)
        )

        row = cursor.fetchone()

        if row is None:
            return None

        return row["password_hash"]


# Determine whether an active user must change their password
# before accessing protected application functions.
def get_must_change_password(username: str) -> bool:
    with closing(get_connection()) as conn:
        row = conn.execute(
            """
            SELECT must_change_password
            FROM users
            WHERE username = ? AND is_active = 1
            """,
            (username,)
        ).fetchone()

        if row is None:
            raise ValueError("User not found or inactive.")

        # Convert the SQLite integer flag into a Python boolean.
        return bool(row["must_change_password"])


# Retrieve the currently assigned role of an active user.
# The backend uses this information when enforcing role-based access.
def get_user_role(username: str) -> str | None:
    with closing(get_connection()) as conn:
        cursor = conn.execute(
            """
            SELECT role FROM users
            WHERE username = ? AND is_active = 1
            """,
            (username,)
        )

        row = cursor.fetchone()

        if row is None:
            return None

        return row["role"]


# Update the assigned role of an active user account.
def change_user_role(username: str, new_role: str) -> None:

    # Restrict role assignments to supported application roles.
    if new_role not in ("user", "manager", "admin"):
        raise ValueError("Invalid user role.")

    with closing(get_connection()) as conn:
        with conn:

            # Update the assigned role and account modification timestamp.
            cursor = conn.execute(
                """
                UPDATE users
                SET role = ?, updated_at = ?
                WHERE username = ? AND is_active = 1
                """,
                (
                    new_role,
                    datetime.now(timezone.utc).isoformat(),
                    username
                )
            )

            if cursor.rowcount == 0:
                raise ValueError("User not found or inactive.")


# Create a new user account with a previously hashed temporary password.
def add_user(username: str, hashed_password: str, user_role: str) -> None:

    # Remove leading and trailing whitespace from the username.
    username = username.strip()

    # Prevent empty usernames.
    if not username:
        raise ValueError("Username cannot be empty.")

    # Validate the assigned role before creating the account.
    if user_role not in ("user", "manager", "admin"):
        raise ValueError("Invalid user role.")

    # Generate UTC timestamps for account creation and modification.
    now = datetime.now(timezone.utc).isoformat()

    try:
        with closing(get_connection()) as conn:
            with conn:

                # Create the account and require the user to replace
                # their temporary password before accessing the application.
                # The account is active by default, as defined in schema.sql.
                conn.execute(
                    """
                    INSERT INTO users
                    (username, password_hash, role, must_change_password, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (username, hashed_password, user_role, 1, now, now)
                )

    # Convert duplicate username errors into a consistent application error.
    # Other database constraint violations are passed to the caller.
    except sqlite3.IntegrityError as error:
        if "users.username" in str(error):
            raise ValueError("User already exists.") from error
        raise


# Deactivate an existing user account without deleting its database record.
def delete_user(username: str) -> None:
    with closing(get_connection()) as conn:
        with conn:

            # Disable the account while preserving its associated data,
            # including conversation history and audit records.
            # Session validation rejects requests from inactive accounts.
            cursor = conn.execute(
                """
                UPDATE users
                SET is_active = 0, updated_at = ?
                WHERE username = ? AND is_active = 1
                """,
                (datetime.now(timezone.utc).isoformat(), username,)
            )

            if cursor.rowcount == 0:
                raise ValueError("User not found or inactive.")


# Reactivate a previously deactivated user account.
def activate_user(username: str) -> None:
    now = datetime.now(timezone.utc).isoformat()

    with closing(get_connection()) as conn:
        with conn:

            # Restore account access and require a password change
            # before the user can resume normal application access.
            cursor = conn.execute(
                """
                UPDATE users
                SET is_active = 1,
                    must_change_password = 1,
                    updated_at = ?
                WHERE username = ? AND is_active = 0
                """,
                (now, username)
            )

            if cursor.rowcount == 0:
                raise ValueError("User not found or already active.")

            # Revoke existing sessions so tokens issued before deactivation
            # cannot be reused after the account is reactivated.
            # Both operations are committed within the same transaction.
            conn.execute(
                """
                UPDATE sessions
                SET revoked_at = ?
                WHERE user_id = (
                    SELECT user_id
                    FROM users
                    WHERE username = ?
                )
                AND revoked_at IS NULL
                """,
                (now, username)
            )


# Retrieve active user accounts for the manager interface.
def manager_get_users() -> list[dict]:
    with closing(get_connection()) as conn:

        # Return only the account information required by the interface.
        # Exclude inactive accounts and stored password hashes.
        cursor = conn.execute(
            """
            SELECT user_id, username, role
            FROM users
            WHERE is_active = 1 ORDER BY username
            """
        )

        rows = cursor.fetchall()

        return [dict(row) for row in rows]


# Retrieve active and inactive user accounts for the administrator interface.
def admin_get_users() -> list[dict]:
    with closing(get_connection()) as conn:

        # Include account status so administrators can identify
        # accounts that can be deactivated or reactivated.
        # Stored password hashes are excluded from the results.
        cursor = conn.execute(
            """
            SELECT user_id, username, role, is_active
            FROM users
            ORDER BY username
            """
        )

        rows = cursor.fetchall()

        return [dict(row) for row in rows]


# Replace an active user's password with a temporary password hash,
# require a password change, and invalidate existing sessions.
def admin_reset_password(username: str, password_hash: str) -> int:
    """Set a temporary password, require the user to replace it, and revoke sessions."""

    now = datetime.now(timezone.utc).isoformat()

    with closing(get_connection()) as conn:
        with conn:

            # Identify the active account associated with the reset request.
            user = conn.execute(
                "SELECT user_id FROM users WHERE username = ? AND is_active = 1",
                (username,)
            ).fetchone()

            if user is None:
                raise ValueError("User not found or inactive.")

            user_id = user["user_id"]

            # Replace the stored password hash and require the user
            # to change their temporary password at the next login.
            conn.execute(
                """
                UPDATE users
                SET password_hash = ?, must_change_password = 1, updated_at = ?
                WHERE user_id = ? AND is_active = 1
                """,
                (password_hash, now, user_id)
            )

            # Revoke all non-revoked sessions associated with the account.
            # The password update and session revocation are committed
            # within the same transaction.
            conn.execute(
                """
                UPDATE sessions
                SET revoked_at = ?
                WHERE user_id = ? AND revoked_at IS NULL
                """,
                (now, user_id)
            )

    # Return the ID of the account whose password was reset.
    return user_id