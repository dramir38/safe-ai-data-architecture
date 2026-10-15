# Password hashing and verification, authenticated sessions
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, VerificationError, InvalidHashError

# initialize the hasher
ph = PasswordHasher()

# Compare two passwords (used when changing passwords)
def password_match(password: str, password2: str) -> bool:
    return password == password2

# Generate an Argon2 hash for a password
def hash_password(password: str) -> str:
    return ph.hash(password)

# checks password against a hashed password
def verify_password(password: str, hashed_password: str) -> bool:
    try:
        return ph.verify(hashed_password, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False