# All code here is a placeholder. It uses a temporary user storage to test for logic.


import secrets
import string
from auth import hash_password, verify_password

# Temporary user storage until SQLite integration
TEST_USERS = {
    "test": {
        "password_hash": hash_password("TestPassword123!"),
        "role": "user"
    },
    "admin": {
        "password_hash": hash_password("AdminPassword123!"),
        "role": "admin"
    }
}

# generates a random first time password
def generate_password() -> str:
    alphabet = string.ascii_letters + string.digits + string.punctuation

    return "".join(
        secrets.choice(alphabet)
        for _ in range(12)
    )

# allows a user to change their password
def change_password(username: str, old_password: str, new_password: str) -> None:
    if username not in TEST_USERS:
        raise ValueError ("User not found")
    stored_hash = TEST_USERS[username]["password_hash"]

    if not verify_password(old_password, stored_hash):
        raise ValueError ("Current password is incorrect")

    TEST_USERS[username]["password_hash"] = hash_password(new_password)
    #raise NotImplementedError

# checks if a username is in the database
def verify_user(username: str) -> bool:
    # To do: Check whether the username exists in the db
    return username in TEST_USERS
    #raise NotImplementedError

# retrieves hashed password for the associated user from the db
def get_password_hash(username: str) -> str | None:
    # To do: retrieve password hash from the db
    user = TEST_USERS.get(username)
    if user is None:
        return None
    return user["password_hash"]
    #raise NotImplementedError

# retrieves user's role from the db
def get_user_role(username: str) -> str | None:
    # To do: retrieve user role from the db
    user = TEST_USERS.get(username)
    if user is None:
        return None
    return user["role"]
    #raise NotImplementedError

# allows an ADMIN to change user roles
def change_user_role(username: str, new_role: str) -> None:
    if username not in TEST_USERS:
        raise ValueError ("User not found")
    if new_role not in ("user", "manager", "admin"):
        raise ValueError ("Invalid role specified")
    TEST_USERS[username]["role"] = new_role
    #raise NotImplementedError

# allows an ADMIN to add a new user to the db
def add_user(username: str, hashed_password: str, user_role: str) -> None:
    # Check for duplicate usernames
    # Insert user information into db
    if username in TEST_USERS:
        raise ValueError("User already exists")
    if user_role not in ("user", "manager", "admin"):
        raise ValueError("Invalid user role")
    TEST_USERS[username] = {
        "password_hash": hashed_password,
        "role": user_role
    }
    #raise NotImplementedError

# allows an ADMIN to delete a user
def delete_user(username: str) -> None:
    # deletes a selected user
    if username not in TEST_USERS:
        raise ValueError("User not found")
    del TEST_USERS[username]
    #raise NotImplementedError

# allows an ADMIN or MANAGER to view all users in the database
def get_users() -> list[dict]:
    # returns all users and their role
    return [
        {
            "username": username,
            "role": account["role"]
        }
        for username, account in TEST_USERS.items()
    ]
    # raise NotImplementedError