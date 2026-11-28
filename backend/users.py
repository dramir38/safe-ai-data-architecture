import secrets
import string
import sqlite3
from datetime import datetime, timezone, timedelta

from contextlib import closing
from sqlite_db import get_connection

# Five consecutive failed logins lock an account for fifteen minutes.
LOGIN_LOCKOUT_THRESHOLD = 5
LOGIN_LOCKOUT_MINUTES = 15


def get_login_lockout(username: str) -> dict | None:
    """Return active lockout details and clear expired lockouts."""

    with closing(get_connection()) as conn:
        with conn:

            # Prevent concurrent writes while checking lockout status.
            conn.execute("BEGIN IMMEDIATE")

            now = datetime.now(timezone.utc)

            row = conn.execute(
                """
                SELECT failed_login_attempts, locked_until
                FROM users
                WHERE username = ? AND is_active = 1
                """,
                (username,)
            ).fetchone()

            if row is None:
                return None

            locked_until = row["locked_until"]

            if locked_until:
                expiry = datetime.fromisoformat(locked_until)

                # Reject access while the lockout remains active.
                if expiry > now:
                    return {
                        "locked": True,
                        "failed_attempts": row["failed_login_attempts"],
                        "locked_until": locked_until
                    }

                # Clear the expired lockout and reset the counter.
                conn.execute(
                    """
                    UPDATE users
                    SET failed_login_attempts = 0,
                        locked_until = NULL
                    WHERE username = ? AND is_active = 1
                    """,
                    (username,)
                )

                return {
                    "locked": False,
                    "failed_attempts": 0,
                    "locked_until": None
                }

            return {
                "locked": False,
                "failed_attempts": row["failed_login_attempts"],
                "locked_until": None
            }


def record_failed_login(username: str, expected_password_hash: str) -> dict | None:
    """Automatically record a failed login and lock the account at the threshold."""

    with closing(get_connection()) as conn:
        conn.execute("BEGIN IMMEDIATE")
        now = datetime.now(timezone.utc)
        row = conn.execute(
            """
            SELECT failed_login_attempts, locked_until
            FROM users
            WHERE username = ?
              AND is_active = 1
              AND password_hash = ?
            """,
            (username, expected_password_hash)
        ).fetchone()
        if row is None:
            conn.commit()
            return None
        attempts = row["failed_login_attempts"]

        if row["locked_until"]:
            expiry = datetime.fromisoformat(row["locked_until"])

            if expiry > now:
                conn.commit()
                return {
                    "locked": True,
                    "failed_attempts": attempts,
                    "locked_until": row["locked_until"]
                }

            # Start a new attempt cycle after the lockout expires.
            attempts = 0

        attempts += 1
        locked_until = None
        if attempts >= LOGIN_LOCKOUT_THRESHOLD:
            locked_until = (now + timedelta(minutes=LOGIN_LOCKOUT_MINUTES)).isoformat()
            attempts = LOGIN_LOCKOUT_THRESHOLD
        conn.execute(
            """UPDATE users SET failed_login_attempts = ?, locked_until = ?
               WHERE username = ? AND is_active = 1""",
            (attempts, locked_until, username)
        )
        conn.commit()
        return {"locked": locked_until is not None, "failed_attempts": attempts,
                "locked_until": locked_until}


# generates a random first time password
def generate_password() -> str:
    alphabet = string.ascii_letters + string.digits + string.punctuation

    return "".join(
        secrets.choice(alphabet)
        for _ in range(12)
    )

# allows a user to change their password
def change_password(username: str, password_hash: str) -> None:
    with closing(get_connection()) as conn:
        with conn:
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

            if cursor.rowcount == 0:
                raise ValueError("User not found or inactive.")

# checks if a username is in the database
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

# Retrieves the stored password hash for an active user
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

# Check whether a user must change their password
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

        return bool(row["must_change_password"])

# retrieves user's role from the db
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

# Allows an ADMIN to change user roles
def change_user_role(username: str, new_role: str) -> None:
    # Validate requested role
    if new_role not in ("user", "manager", "admin"):
        raise ValueError("Invalid user role.")

    with closing(get_connection()) as conn:
        with conn:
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

# Allows an ADMIN to add a new user to the db
def add_user(username: str, hashed_password: str, user_role: str) -> None:
    # Validate username
    username = username.strip()

    if not username:
        raise ValueError("Username cannot be empty.")

    # Validate assigned role
    if user_role not in ("user", "manager", "admin"):
        raise ValueError("Invalid user role.")

    # Generate timestamps
    now = datetime.now(timezone.utc).isoformat()

    try:
        with closing(get_connection()) as conn:
            with conn:
                conn.execute(
                    """
                    INSERT INTO users
                    (username, password_hash, role, must_change_password, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (username, hashed_password, user_role, 1, now, now)
                )

    except sqlite3.IntegrityError as error:
        if "users.username" in str(error):
            raise ValueError("User already exists.") from error
        raise

# allows an ADMIN to delete a user
def delete_user(username: str) -> None:
    with closing(get_connection()) as conn:
        with conn:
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

# allows an ADMIN to reactivate a user
def activate_user(username: str) -> None:
    now = datetime.now(timezone.utc).isoformat()

    with closing(get_connection()) as conn:
        with conn:
            cursor = conn.execute(
                """
                UPDATE users
                SET is_active = 1,
                    must_change_password = 1,
                    failed_login_attempts = 0,
                    locked_until = NULL,
                    updated_at = ?
                WHERE username = ? AND is_active = 0
                """,
                (now, username)
            )

            if cursor.rowcount == 0:
                raise ValueError("User not found or already active.")

            # Invalidate any sessions from before deactivation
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


# Allows an MANAGER to view all current users in the database
def manager_get_users() -> list[dict]:
    with closing(get_connection()) as conn:
        cursor = conn.execute(
            """
            SELECT user_id, username, role
            FROM users
            WHERE is_active = 1 AND role != 'admin' ORDER BY username
            """
        )

        rows = cursor.fetchall()

        return [dict(row) for row in rows]

# Allows an ADMIN to view all current and deleted users in the database
def admin_get_users() -> list[dict]:
    with closing(get_connection()) as conn:
        cursor = conn.execute(
            """
            SELECT user_id, username, role, is_active,
                   failed_login_attempts, locked_until
            FROM users
            ORDER BY username
            """
        )

        rows = cursor.fetchall()

        return [dict(row) for row in rows]

def admin_reset_password(username: str, password_hash: str) -> int:
    """Set a temporary password, require the user to replace it, and revoke sessions."""
    now = datetime.now(timezone.utc).isoformat()
    with closing(get_connection()) as conn:
        with conn:
            user = conn.execute(
                "SELECT user_id FROM users WHERE username = ? AND is_active = 1",
                (username,)
            ).fetchone()
            if user is None:
                raise ValueError("User not found or inactive.")

            user_id = user["user_id"]
            conn.execute(
                """
                UPDATE users
                SET password_hash = ?, must_change_password = 1,
                    failed_login_attempts = 0, locked_until = NULL, updated_at = ?
                WHERE user_id = ? AND is_active = 1
                """,
                (password_hash, now, user_id)
            )
            conn.execute(
                """
                UPDATE sessions
                SET revoked_at = ?
                WHERE user_id = ? AND revoked_at IS NULL
                """,
                (now, user_id)
            )
    return user_id