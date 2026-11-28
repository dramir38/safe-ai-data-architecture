import sys
import tempfile
import hashlib
from datetime import datetime, timedelta, timezone
from contextlib import closing

from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import sqlite_db
from sqlite_db import initialize_database, get_connection
from auth import hash_password
from users import add_user, delete_user, get_password_hash
from sessions import create_session, get_session, revoke_session, cleanup_expired_sessions


with tempfile.TemporaryDirectory() as temp_dir:

    test_db = Path(temp_dir) / "test.db"

    initialize_database(test_db)

    with patch.object(sqlite_db, "DB_PATH", test_db):

        # Create a test user
        add_user(
            "testuser",
            hash_password("TestPassword123!"),
            "user"
        )

        # Create a session for the user
        token = create_session("testuser", get_password_hash("testuser"))

        assert isinstance(token, str)
        assert len(token) > 20

        print("PASS: Session token created successfully")

        # Retrieve the session
        session = get_session(token)

        assert session is not None
        assert session["username"] == "testuser"
        assert session["user_id"] == 1

        print("PASS: Session retrieved successfully")

        # Verify an invalid token is rejected
        assert get_session("invalid-token") is None

        print("PASS: Invalid session token rejected")

        # Verify the session is currently valid
        assert get_session(token) is not None

        # Revoke the session
        revoke_session(token)

        # Verify the revoked session is no longer valid
        assert get_session(token) is None

        print("PASS: Revoked session rejected")

        # Verify revoking the same session again causes no errors
        revoke_session(token)

        assert get_session(token) is None

        print("PASS: Repeated revocation handled correctly")

        # Create a fresh session
        expired_token = create_session("testuser", get_password_hash("testuser"))

        # Verify it works before expiration
        assert get_session(expired_token) is not None

        # Hash the token to find its database record
        token_hash = hashlib.sha256(expired_token.encode()).hexdigest()

        # Set expiration to one minute ago
        past_time = (
                datetime.now(timezone.utc) - timedelta(minutes=1)
        ).isoformat()

        with closing(get_connection()) as conn:
            with conn:
                cursor = conn.execute(
                    """
                    UPDATE sessions
                    SET expires_at = ?
                    WHERE token_hash = ?
                    """,
                    (past_time, token_hash)
                )

                assert cursor.rowcount == 1

        # Verify expired session is rejected
        assert get_session(expired_token) is None

        print("PASS: Expired session rejected")

        # Remove expired sessions
        cleanup_expired_sessions()

        # Verify the expired session was deleted
        with closing(get_connection()) as conn:
            cursor = conn.execute(
                """
                SELECT COUNT(*) FROM sessions
                WHERE token_hash = ?
                """,
                (token_hash,)
            )

            remaining = cursor.fetchone()[0]

            assert remaining == 0

        print("PASS: Expired session removed from database")

        # Create a new session for the active user
        active_token = create_session("testuser", get_password_hash("testuser"))

        # Verify the session is valid
        assert get_session(active_token) is not None

        print("PASS: Active user session accepted")

        # Disable the user
        delete_user("testuser")

        # Verify their existing session is now rejected
        assert get_session(active_token) is None

        print("PASS: Disabled user's session rejected")

        # Verify disabled users cannot create new sessions
        try:
            create_session("testuser", get_password_hash("testuser"))

        except ValueError as error:
            assert str(error) == "User not found or inactive."
            print("PASS: Disabled user cannot create new session")

        else:
            raise AssertionError("Disabled user was incorrectly allowed")

print("Initial session tests passed!")