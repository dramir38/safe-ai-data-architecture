import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from auth import hash_password, verify_password, password_match

password = "TestPassword123!"
hashed = hash_password(password)

assert hashed != password
print("PASS: Password is hashed")

assert verify_password(password, hashed) is True
print("PASS: Correct password accepted")

assert verify_password("wrongpassword", hashed) is False
print("PASS: Incorrect password rejected")

assert verify_password(password, "invalid_hash") is False
print("PASS: Invalid password hash rejected")

assert password_match("abc123", "abc123") is True
print("PASS: Matching passwords accepted")

assert password_match("abc123", "xyz789") is False
print("PASS: Different passwords rejected")

print("\nAll authentication utility tests passed!")
