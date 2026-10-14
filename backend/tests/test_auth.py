from backend.auth import hash_password, verify_password, password_match

# Create a password hash
password = "TestPassword123!"
hashed = hash_password(password)

# Test correct password
print("Correct password:", verify_password(password, hashed))

# Test incorrect password
print("Wrong password:", verify_password("wrongpassword", hashed))

# Test invalid hash
print("Invalid hash:", verify_password(password, "invalid_hash"))

# Test password confirmation
print("Matching passwords:", password_match("abc123", "abc123"))
print("Different passwords:", password_match("abc123", "xyz789"))