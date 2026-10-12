# Password hashing and verification, authenticated sessions
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

# initialize the hasher
ph = PasswordHasher()

def password_match(password: str, password2: str) -> bool:
    return password == password2

# returns hashed password
def hash_password(password: str) -> str:
    return ph.hash(password)

# checks password against a hashed password
def verify_password(password: str, hashed_password: str) -> bool:
    try:
        return ph.verify(hashed_password, password)
    except VerifyMismatchError:
        return False