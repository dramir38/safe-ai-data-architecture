"""Interactive, local-only test harness for backend account operations.

Run from the repository root: python backend/tests/test_console.py
This is not an API and does not create persistent authentication sessions.
"""

import getpass
import sys
from pathlib import Path

# Keep existing backend imports (from auth import ..., from users import ...) working.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.auth import hash_password, verify_password
from backend.users import (
    add_user,
    change_password,
    change_user_role,
    delete_user,
    generate_password,
    get_password_hash,
    get_user_role,
    get_users,
    verify_user,
)


def prompt_password(label: str) -> str:
    return getpass.getpass(label)


def authenticate() -> str | None:
    print("\n--- Sign in (local test accounts only) ---")
    for attempt in range(3):
        username = input("Username: ").strip()
        password = prompt_password("Password: ")
        stored_hash = get_password_hash(username) if verify_user(username) else None
        if stored_hash and verify_password(password, stored_hash):
            print(f"Signed in as {username} ({get_user_role(username)})")
            return username
        print("Invalid username or password.")
    print("Too many attempts for this login round.\n")
    return None


def require_admin(username: str) -> bool:
    # Recheck each time. The role must come from the backend store, never input.
    if not verify_user(username) or get_user_role(username) != "admin":
        print("Access denied: administrator role required.")
        return False
    return True


def list_users(username: str) -> None:
    if get_user_role(username) not in ("admin", "manager"):
        print("Access denied: manager or administrator role required.")
        return
    for account in get_users():
        print(f"- {account['username']}: {account['role']}")


def create_user(username: str) -> None:
    if not require_admin(username):
        return
    new_username = input("New username: ").strip()
    role = input("Role (user/manager/admin): ").strip().lower()
    if not new_username or role not in ("user", "manager", "admin"):
        print("Invalid username or role.")
        return
    temporary_password = generate_password()
    add_user(new_username, hash_password(temporary_password), role)
    print(f"Created '{new_username}' ({role}).")
    print(f"Temporary test password: {temporary_password}")
    print("Copy it now. Do not use this console with real accounts.")


def edit_role(username: str) -> None:
    if not require_admin(username):
        return
    target = input("Username to update: ").strip()
    role = input("New role (user/manager/admin): ").strip().lower()
    if target == username:
        print("You cannot change your own role in this test console.")
        return
    if role not in ("user", "manager", "admin"):
        print("Invalid role.")
        return
    change_user_role(target, role)
    print(f"Updated '{target}' to {role}.")


def remove_user(username: str) -> None:
    if not require_admin(username):
        return
    target = input("Username to delete: ").strip()
    if target == username:
        print("You cannot delete your own account in this test console.")
        return
    if input(f"Type DELETE to remove '{target}': ") != "DELETE":
        print("Cancelled.")
        return
    delete_user(target)
    print(f"Deleted '{target}'.")


def update_password(username: str) -> None:
    if not verify_user(username):
        print("Account no longer exists.")
        return
    old = prompt_password("Current password: ")
    new = prompt_password("New password: ")
    confirm = prompt_password("Confirm new password: ")
    if not new or new != confirm:
        print("New passwords are empty or do not match.")
        return
    change_password(username, old, new)
    print("Password updated.")


def user_menu(username: str) -> str:
    while True:
        if not verify_user(username):
            print("Account no longer exists. Signing out.")
            return "logout"
        role = get_user_role(username)
        print(f"\n--- {username} ({role}) ---")
        print("1. Change my password")
        if role in ("admin", "manager"):
            print("2. List users")
        if role == "admin":
            print("3. Create user")
            print("4. Change user role")
            print("5. Delete user")
        print("6. Log out")
        print("7. Exit")
        choice = input("Select option: ").strip()
        try:
            if choice == "1":
                update_password(username)
            elif choice == "2":
                list_users(username)
            elif choice == "3":
                create_user(username)
            elif choice == "4":
                edit_role(username)
            elif choice == "5":
                remove_user(username)
            elif choice == "6":
                return "logout"
            elif choice == "7":
                return "exit"
            else:
                print("Invalid option.")
        except (ValueError, NotImplementedError) as exc:
            print(f"Operation failed: {exc}")


def main() -> None:
    print("SAFE AI — LOCAL ACCOUNT TEST CONSOLE")
    print("Accounts are temporary; changes disappear after exiting.")
    while True:
        try:
            username = authenticate()
            if username and user_menu(username) == "exit":
                break
        except (EOFError, KeyboardInterrupt):
            print("\nExiting.")
            break


if __name__ == "__main__":
    main()
