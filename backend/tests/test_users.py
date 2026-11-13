import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import sqlite_db
from sqlite_db import initialize_database
from auth import hash_password, verify_password
from users import (
    add_user,
    verify_user,
    get_password_hash,
    get_user_role,
    change_user_role,
    admin_get_users,
    change_password,
    delete_user
)

with tempfile.TemporaryDirectory() as temp_dir:

    test_db = Path(temp_dir) / "test.db"

    # Initialize a fresh database
    initialize_database(test_db)

    # Temporarily redirect user functions to the test database
    with patch.object(sqlite_db, "DB_PATH", test_db):

        # Create a test account
        password = "TestPassword123!"
        hashed = hash_password(password)

        add_user("testuser", hashed, "user")

        # Verify account creation
        assert verify_user("testuser") is True
        print("PASS: User created successfully")

        # Verify password retrieval and authentication
        stored_hash = get_password_hash("testuser")

        assert stored_hash is not None
        assert verify_password(password, stored_hash) is True
        print("PASS: Password hash retrieved and verified")

        # Verify assigned role
        assert get_user_role("testuser") == "user"
        print("PASS: User role retrieved correctly")

        # Test changing a user's role
        change_user_role("testuser", "manager")

        assert get_user_role("testuser") == "manager"

        print("PASS: User role updated successfully")

        # Test retrieving the user list
        users = admin_get_users()

        assert len(users) == 1
        assert users[0]["username"] == "testuser"
        assert users[0]["role"] == "manager"
        assert users[0]["is_active"] == 1

        print("PASS: User list retrieved successfully")

        # Test changing a user's password
        new_password = "NewTestPassword456!"
        new_hash = hash_password(new_password)

        change_password("testuser", new_hash)

        # Retrieve the updated password hash
        updated_hash = get_password_hash("testuser")

        # Verify the new password works
        assert verify_password(new_password, updated_hash) is True

        # Verify the old password no longer works
        assert verify_password(password, updated_hash) is False

        print("PASS: User password updated successfully")

        # Test duplicate username rejection
        try:
            add_user("testuser", hash_password("AnotherPassword123!"), "admin")

        except ValueError as error:
            assert str(error) == "User already exists."
            print("PASS: Duplicate username rejected")

        else:
            raise AssertionError("Duplicate username was incorrectly allowed")

        # Verify the original account wasn't modified
        assert get_user_role("testuser") == "manager"
        assert verify_password(
            new_password,
            get_password_hash("testuser")
        ) is True

        print("PASS: Original account remains unchanged")

        # Test invalid role during account creation
        try:
            add_user("invaliduser", hash_password("TestPassword123!"), "superadmin")

        except ValueError as error:
            assert str(error) == "Invalid user role."
            print("PASS: Invalid role rejected during account creation")

        else:
            raise AssertionError("Invalid role was incorrectly accepted")

        # Verify no account was created
        assert verify_user("invaliduser") is False

        # Test invalid role during role change
        try:
            change_user_role("testuser", "superadmin")

        except ValueError as error:
            assert str(error) == "Invalid user role."
            print("PASS: Invalid role change rejected")

        else:
            raise AssertionError("Invalid role change was incorrectly allowed")

        # Verify existing role remains unchanged
        assert get_user_role("testuser") == "manager"

        print("PASS: Original user role preserved")

        # Test disabling a user account
        delete_user("testuser")

        # Disabled users should no longer be available for authentication
        assert verify_user("testuser") is False
        assert get_password_hash("testuser") is None
        assert get_user_role("testuser") is None

        print("PASS: Disabled user cannot authenticate")

        # Verify account still exists but is inactive
        users = admin_get_users()

        test_user = next(
            user for user in users
            if user["username"] == "testuser"
        )

        assert test_user["is_active"] == 0

        print("PASS: Disabled account preserved in database")

        # Test disabling an already inactive account
        try:
            delete_user("testuser")

        except ValueError as error:
            assert str(error) == "User not found or inactive."
            print("PASS: Already disabled account rejected")

        else:
            raise AssertionError("Disabled account was incorrectly modified")

print("Initial user tests passed!")