'''
create session (user id) - generates a secure session token for authenticated users
get and validate session (token) - find the session, confirm it exists, is valid and not expired
revoke session (token) - delete the session when someone logs out
cleanup expired tokens - removed expired sessions from storage
'''
import secrets
import hashlib

from datetime import datetime, timezone, timedelta
from contextlib import closing
from sqlite_db import get_connection


SESSION_DURATION = timedelta(minutes=30)


def create_session(username: str) -> str:

    # Generate a secure random token
    token = secrets.token_urlsafe(32)

    # Hash the token before storing it
    token_hash = hashlib.sha256(token.encode()).hexdigest()

    # Generate timestamps
    created_at = datetime.now(timezone.utc)
    expires_at = created_at + SESSION_DURATION

    with closing(get_connection()) as conn:

        # Retrieve the associated user's ID
        cursor = conn.execute(
            """
            SELECT user_id FROM users
            WHERE username = ? AND is_active = 1
            """,
            (username,)
        )

        user = cursor.fetchone()

        if user is None:
            raise ValueError("User not found or inactive.")

        # Store the session
        with conn:
            conn.execute(
                """
                INSERT INTO sessions
                (user_id, token_hash, created_at, expires_at)
                VALUES (?, ?, ?, ?)
                """,
                (
                    user["user_id"],
                    token_hash,
                    created_at.isoformat(),
                    expires_at.isoformat()
                )
            )

    # Return the original token
    return token

def get_session(token: str) -> dict | None:

    # Hash the incoming token
    token_hash = hashlib.sha256(token.encode()).hexdigest()

    # Get current UTC timestamp
    now = datetime.now(timezone.utc).isoformat()

    with closing(get_connection()) as conn:
        cursor = conn.execute(
            """
            SELECT s.user_id, u.username, s.expires_at
            FROM sessions AS s
            JOIN users AS u ON s.user_id = u.user_id
            WHERE s.token_hash = ?
              AND s.revoked_at IS NULL
              AND s.expires_at > ?
              AND u.is_active = 1
            """,
            (token_hash, now)
        )

        session = cursor.fetchone()

        if session is None:
            return None

        return dict(session)

def revoke_session(token: str) -> None:
    # Hash the incoming token
    token_hash = hashlib.sha256(token.encode()).hexdigest()

    with closing(get_connection()) as conn:
        with conn:
            conn.execute(
                """
                UPDATE sessions
                SET revoked_at = ?
                WHERE token_hash = ?
                  AND revoked_at IS NULL
                """,
                (datetime.now(timezone.utc).isoformat(), token_hash)
            )

def cleanup_expired_sessions() -> None:
    # Get current UTC timestamp
    current_time = datetime.now(timezone.utc).isoformat()

    with closing(get_connection()) as conn:
        with conn:
            conn.execute(
                """
                DELETE FROM sessions
                WHERE expires_at <= ?
                """,
                (current_time,)
            )

def revoke_all_user_sessions(user_id: int) -> None:
    """Revoke every active session after an account password change."""
    with closing(get_connection()) as conn:
        with conn:
            conn.execute(
                """
                UPDATE sessions
                SET revoked_at = ?
                WHERE user_id = ? AND revoked_at IS NULL
                """,
                (datetime.now(timezone.utc).isoformat(), user_id)
            )