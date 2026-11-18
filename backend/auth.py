# Password hashing, verification, and comparison utilities.

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, VerificationError, InvalidHashError


# Initialize the Argon2 password hasher using its default settings.
ph = PasswordHasher()


# Compare two plaintext passwords to confirm they match.
# Used during password changes to validate password confirmation.
def password_match(password: str, password2: str) -> bool:
    return password == password2


# Generate an Argon2id password hash for secure storage.
# Argon2 automatically generates a random salt for each hash.
def hash_password(password: str) -> str:
    return ph.hash(password)


# Verify a supplied password against its stored password hash.
def verify_password(password: str, hashed_password: str) -> bool:
    try:
        return ph.verify(hashed_password, password)

    # Reject authentication if the password does not match,
    # the stored hash is invalid, or verification fails.
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False