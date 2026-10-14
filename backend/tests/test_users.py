import sys
from pathlib import Path

# Allow importing modules from the backend folder
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.users import verify_user, get_password_hash, get_user_role, add_user, change_user_role, change_password, get_users, delete_user
from backend.auth import verify_password, hash_password


def run_tests():
    assert verify_user("test") is True
    print("PASS: Existing user")

    assert verify_user("admin") is True
    print("PASS: Existing admin")

    assert verify_user("unknown") is False
    print("PASS: Nonexistent user")

    hashed = get_password_hash("test")
    assert verify_password("TestPassword123!", hashed) is True
    print("PASS: Correct password")

    assert verify_password("WrongPassword!", hashed) is False
    print("PASS: Incorrect password")

    assert get_password_hash("unknown") is None
    print("PASS: Nonexistent user hash")

    assert get_user_role("test") == "user"
    print("PASS: Regular user role")

    assert get_user_role("admin") == "admin"
    print("PASS: Administrator role")

    assert get_user_role("unknown") is None
    print("PASS: Unknown user has no role")

    # Create a temporary account
    add_user("newuser", hash_password("NewPassword123!"), "user")

    assert verify_user("newuser") is True
    print("PASS: New user created")

    assert get_user_role("newuser") == "user"
    print("PASS: New user assigned correct role")

    assert verify_password(
        "NewPassword123!",
        get_password_hash("newuser")
    ) is True
    print("PASS: New user's password verified")

    # Reject duplicate usernames
    try:
        add_user("newuser", hash_password("AnotherPassword123!"), "user")
        raise AssertionError("Duplicate username was accepted")
    except ValueError:
        print("PASS: Duplicate username rejected")

    # Reject invalid roles
    try:
        add_user("badrole", hash_password("Password123!"), "superadmin")
        raise AssertionError("Invalid role was accepted")
    except ValueError:
        print("PASS: Invalid role rejected")

    # Change user role
    change_user_role("newuser", "manager")

    assert get_user_role("newuser") == "manager"
    print("PASS: User role changed")

    # Reject invalid role
    try:
        change_user_role("newuser", "superadmin")
    except ValueError:
        print("PASS: Invalid role change rejected")
    else:
        raise AssertionError("Invalid role was accepted")

    # Reject nonexistent user
    try:
        change_user_role("unknown", "admin")
    except ValueError:
        print("PASS: Unknown user's role change rejected")
    else:
        raise AssertionError("Unknown user was accepted")

    # Successfully change password
    change_password("newuser", "NewPassword123!", "UpdatedPassword456!")

    assert verify_password(
        "UpdatedPassword456!",
        get_password_hash("newuser")
    ) is True
    print("PASS: Password changed successfully")

    # Old password should no longer work
    assert verify_password(
        "NewPassword123!",
        get_password_hash("newuser")
    ) is False
    print("PASS: Old password rejected")

    # Incorrect current password
    try:
        change_password("newuser", "WrongPassword!", "AnotherPassword123!")
    except ValueError:
        print("PASS: Incorrect current password rejected")
    else:
        raise AssertionError("Incorrect current password was accepted")

    # Nonexistent user
    try:
        change_password("unknown", "OldPassword123!", "NewPassword123!")
    except ValueError:
        print("PASS: Unknown user password change rejected")
    else:
        raise AssertionError("Unknown user's password was changed")

    # Retrieve user accounts
    users = get_users()

    assert isinstance(users, list)
    assert any(user["username"] == "test" for user in users)
    print("PASS: User list retrieved")

    # Ensure password hashes aren't exposed
    assert all("password_hash" not in user for user in users)
    print("PASS: Password hashes excluded")

    # Delete a user
    delete_user("newuser")

    assert verify_user("newuser") is False
    print("PASS: User deleted")

    # Reject deletion of nonexistent user
    try:
        delete_user("unknown")
    except ValueError:
        print("PASS: Unknown user deletion rejected")
    else:
        raise AssertionError("Nonexistent user deletion was accepted")

    print("\nAll 25 user tests passed!")


if __name__ == "__main__":
    run_tests()