import secrets
import string
from auth import hash_password

# generates a random first time password
def generate_password() -> str:
    alphabet = string.ascii_letters + string.digits + string.punctuation

    return "".join(
        secrets.choice(alphabet)
        for _ in range(12)
    )

# allows a user to change their password
def change_password(username: str, old_password: str, new_password: str) -> None:
    raise NotImplementedError

# checks if a username is in the database
def verify_user(username: str) -> bool:
    # To do: Check whether the username exists in the db
    if (username == 'test'):
        return True
    #raise NotImplementedError

# retrieves hashed password for the associated user from the db
def get_password_hash(username: str) -> str | None:
    # To do: retrieve password hash from the db
    return hash_password(username)
    #raise NotImplementedError

# retrieves user's role from the db
def get_user_role(username: str) -> str | None:
    # To do: retrieve user role from the db
    return 'user'
    #raise NotImplementedError

# allows an ADMIN to change user roles
def change_user_role(current_role: str, new_role: str) -> None:
    raise NotImplementedError

# allows an ADMIN to add a new user to the db
def add_user(username: str, hashed_password: str, user_role: str) -> None:
    # Check for duplicate usernames
    # Insert user information into db
    raise NotImplementedError

# allows an ADMIN to delete a user
def delete_user(username: str) -> None:
    # deletes a selected user
    raise NotImplementedError

# allows an ADMIN or MANAGER to view all users in the database
def get_users() -> str:
    # returns all users and their role
    raise NotImplementedError