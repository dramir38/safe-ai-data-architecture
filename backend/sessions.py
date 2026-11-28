# Server-side session management and CSRF protection.
# Handles session creation, validation, expiration, revocation,
# and session-bound CSRF token generation and verification.

import secrets
import hashlib
import hmac

from datetime import datetime, timezone, timedelta
from contextlib import closing
from sqlite_db import get_connection


# ============================================================
# SESSION MANAGEMENT
# ============================================================

# Sessions expire 30 minutes after creation.
SESSION_DURATION = timedelta(minutes=30)

class LoginLockedError(Exception):
    """Raised when an account is locked during authentication."""
    pass

# Create an authenticated session for an active, unlocked account.
def create_session(username: str, expected_password_hash: str) -> str:

    # Generate a cryptographically secure random session token.
    token = secrets.token_urlsafe(32)

    # Store only the SHA-256 hash of the session token.
    token_hash = hashlib.sha256(token.encode()).hexdigest()

    with closing(get_connection()) as conn:
        with conn:

            # Prevent concurrent account updates during session creation.
            conn.execute("BEGIN IMMEDIATE")

            created_at = datetime.now(timezone.utc)
            expires_at = created_at + SESSION_DURATION

            # Recheck the account status, password hash, and lockout.
            user = conn.execute(
                """
                SELECT user_id, password_hash, locked_until
                FROM users
                WHERE username = ? AND is_active = 1
                """,
                (username,)
            ).fetchone()

            if user is None:
                raise ValueError("User not found or inactive.")

            # Reject authentication if the password changed
            # after the original credential verification.
            if user["password_hash"] != expected_password_hash:
                raise ValueError("Account credentials have changed.")

            # Prevent session creation during an active lockout.
            if user["locked_until"]:
                expiry = datetime.fromisoformat(user["locked_until"])

                if expiry > created_at:
                    raise LoginLockedError("Account temporarily locked.")

            # Clear failed attempts after successful authentication.
            conn.execute(
                """
                UPDATE users
                SET failed_login_attempts = 0,
                    locked_until = NULL
                WHERE user_id = ?
                """,
                (user["user_id"],)
            )

            # Store the authenticated session.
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

    # Return the original token for delivery through the session cookie.
    return token


# Validate a session token and retrieve its associated user information.
def get_session(token: str) -> dict | None:

    # Hash the submitted token to locate its server-side session record.
    token_hash = hashlib.sha256(token.encode()).hexdigest()

    # Retrieve the current UTC timestamp for expiration validation.
    now = datetime.now(timezone.utc).isoformat()

    with closing(get_connection()) as conn:

        # A session is valid only if its token matches, it has not
        # been revoked or expired, and its associated account is active.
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

        # Return None when the session fails any validation requirement.
        if session is None:
            return None

        return dict(session)


# Invalidate an individual session, typically during logout.
def revoke_session(token: str) -> None:

    # Hash the submitted token to identify the stored session.
    token_hash = hashlib.sha256(token.encode()).hexdigest()

    with closing(get_connection()) as conn:
        with conn:

            # Mark the session as revoked rather than immediately deleting it.
            # Subsequent authentication attempts using this token will fail.
            conn.execute(
                """
                UPDATE sessions
                SET revoked_at = ?
                WHERE token_hash = ?
                  AND revoked_at IS NULL
                """,
                (datetime.now(timezone.utc).isoformat(), token_hash)
            )


# Remove expired session records from persistent storage.
def cleanup_expired_sessions() -> None:

    current_time = datetime.now(timezone.utc).isoformat()

    with closing(get_connection()) as conn:
        with conn:

            # Delete expired sessions to prevent unnecessary database growth.
            # Session validation independently rejects expired tokens,
            # even if cleanup has not yet occurred.
            conn.execute(
                """
                DELETE FROM sessions
                WHERE expires_at <= ?
                """,
                (current_time,)
            )


# Invalidate all non-revoked sessions associated with a user account.
# Used when existing session tokens should no longer provide access,
# such as after a password change.
def revoke_all_user_sessions(user_id: int) -> None:

    with closing(get_connection()) as conn:
        with conn:

            # Revoke every non-revoked session belonging to the user,
            # including sessions established on other browsers or devices.
            conn.execute(
                """
                UPDATE sessions
                SET revoked_at = ?
                WHERE user_id = ? AND revoked_at IS NULL
                """,
                (datetime.now(timezone.utc).isoformat(), user_id)
            )


# ============================================================
# CSRF PROTECTION
# ============================================================

# Generate a CSRF token associated with an authenticated session.
def generate_csrf_token(session_token: str) -> str | None:

    # Step 1: Confirm the session is valid before issuing a CSRF token.
    if not get_session(session_token):
        return None

    # Step 2: Derive a separate CSRF token using HMAC-SHA256.
    # Using the session token as the HMAC key binds the CSRF token
    # to that session and produces a consistent token for its lifetime.
    csrf_token = hmac.new(
        session_token.encode(),
        b"safe-ai-csrf-v1",
        hashlib.sha256
    ).hexdigest()

    # Step 3: Hash the session token for database lookup and the
    # CSRF token for storage. Neither original token is stored.
    session_hash = hashlib.sha256(
        session_token.encode()
    ).hexdigest()

    csrf_hash = hashlib.sha256(
        csrf_token.encode()
    ).hexdigest()

    now = datetime.now(timezone.utc).isoformat()

    # Step 4: Associate the CSRF hash with the session.
    # Recheck session expiration and revocation before updating the record.
    with closing(get_connection()) as conn:
        with conn:
            cursor = conn.execute(
                """
                UPDATE sessions
                SET csrf_token_hash = ?
                WHERE token_hash = ?
                  AND revoked_at IS NULL
                  AND expires_at > ?
                """,
                (csrf_hash, session_hash, now)
            )

    # Do not issue a token if the session record could not be updated.
    if cursor.rowcount != 1:
        return None

    # Return only the CSRF token to the backend for delivery to the frontend.
    return csrf_token


# Verify that a submitted CSRF token belongs to a valid authenticated session.
def validate_csrf_token(
    session_token: str,
    csrf_token: str | None
) -> bool:

    # Step 1: Reject requests with missing session or CSRF tokens.
    if not session_token or not csrf_token:
        return False

    # Step 2: Hash both submitted tokens for database lookup and comparison.
    session_hash = hashlib.sha256(
        session_token.encode()
    ).hexdigest()

    csrf_hash = hashlib.sha256(
        csrf_token.encode()
    ).hexdigest()

    now = datetime.now(timezone.utc).isoformat()

    # Step 3: Retrieve the stored CSRF hash only if the associated
    # session is valid and the user account remains active.
    with closing(get_connection()) as conn:
        row = conn.execute(
            """
            SELECT s.csrf_token_hash
            FROM sessions AS s
            JOIN users AS u ON s.user_id = u.user_id
            WHERE s.token_hash = ?
              AND s.revoked_at IS NULL
              AND s.expires_at > ?
              AND u.is_active = 1
            """,
            (session_hash, now)
        ).fetchone()

    # Reject invalid sessions or sessions without an issued CSRF token.
    if row is None or row["csrf_token_hash"] is None:
        return False

    # Step 4: Recalculate the expected CSRF token using the same
    # HMAC-SHA256 derivation used during token generation.
    expected_token = hmac.new(
        session_token.encode(),
        b"safe-ai-csrf-v1",
        hashlib.sha256
    ).hexdigest()

    # Step 5: Verify the token's session binding and stored hash.
    # Use timing-resistant comparisons to reduce the risk of timing attacks.
    return (
        secrets.compare_digest(csrf_token, expected_token)
        and secrets.compare_digest(
            csrf_hash,
            row["csrf_token_hash"]
        )
    )