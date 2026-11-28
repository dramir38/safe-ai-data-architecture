"""Regression tests for saved chats surviving logout/login and admin resets."""
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import sqlite_db
from sqlite_db import initialize_database
from auth import hash_password, verify_password
from users import add_user, admin_reset_password, get_must_change_password, get_password_hash
from sessions import create_session, get_session, revoke_session
from conversations import create_conversation, add_message, get_conversation, list_conversations


def test_conversations_survive_logout_and_new_login():
    with tempfile.TemporaryDirectory() as temp_dir:
        test_db = Path(temp_dir) / "test.db"
        initialize_database(test_db)

        with patch.object(sqlite_db, "DB_PATH", test_db):
            add_user("chatuser", hash_password("OriginalPassword123!"), "user")
            first_token = create_session("chatuser", get_password_hash("chatuser"))
            user_id = get_session(first_token)["user_id"]
            assert user_id is not None

            chat = create_conversation(user_id)
            conversation_id = chat["conversation_id"]
            add_message(user_id, conversation_id, "user", "Show my recent orders")
            add_message(user_id, conversation_id, "assistant", "Here are your recent orders.")

            revoke_session(first_token)
            assert get_session(first_token) is None

            second_token = create_session("chatuser", get_password_hash("chatuser"))
            assert get_session(second_token)["user_id"] == user_id
            saved = get_conversation(user_id, conversation_id)
            assert saved is not None
            assert [message["content"] for message in saved["messages"]] == [
                "Show my recent orders",
                "Here are your recent orders."
            ]
            assert list_conversations(user_id)[0]["conversation_id"] == conversation_id


def test_admin_reset_requires_new_password_and_revokes_existing_sessions():
    with tempfile.TemporaryDirectory() as temp_dir:
        test_db = Path(temp_dir) / "test.db"
        initialize_database(test_db)

        with patch.object(sqlite_db, "DB_PATH", test_db):
            add_user("resetuser", hash_password("OriginalPassword123!"), "user")
            token = create_session("resetuser", get_password_hash("resetuser"))
            assert get_session(token) is not None

            temporary_password = "TemporaryPassword456!"
            admin_reset_password("resetuser", hash_password(temporary_password))

            assert get_session(token) is None
            assert get_must_change_password("resetuser") is True
            stored_hash = get_password_hash("resetuser")
            assert verify_password(temporary_password, stored_hash)
            assert not verify_password("OriginalPassword123!", stored_hash)
