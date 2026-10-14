import sys
import hashlib
from pathlib import Path
from datetime import datetime, timedelta, timezone

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.sessions import create_session, SESSIONS, get_session, revoke_session, cleanup_expired_sessions

token = create_session("admin")

assert isinstance(token, str)
assert len(token) > 0
assert len(SESSIONS) == 1
assert token not in SESSIONS

print("PASS: Session created")
print("PASS: Session stored")
print("PASS: Raw token not stored as dictionary key")

# Retrieve a valid session
session = get_session(token)

assert session is not None
assert session["username"] == "admin"
print("PASS: Valid session retrieved")

# Test an invalid token
assert get_session("invalid-token") is None
print("PASS: Invalid token rejected")

# Test an expired session
token_hash = hashlib.sha256(token.encode()).hexdigest()

SESSIONS[token_hash]["expires_at"] = (
    datetime.now(timezone.utc) - timedelta(minutes=1)
)

assert get_session(token) is None
print("PASS: Expired session rejected")

# Create a new session for revocation testing
logout_token = create_session("admin")

assert get_session(logout_token) is not None
print("PASS: Session exists before logout")

# Revoke the session
revoke_session(logout_token)

assert get_session(logout_token) is None
print("PASS: Revoked session rejected")

# Revoking the same session again should not cause an error
revoke_session(logout_token)
print("PASS: Repeated revocation handled")

# Create two sessions
expired_token = create_session("test")
valid_token = create_session("admin")

# Manually expire the first session
expired_hash = hashlib.sha256(expired_token.encode()).hexdigest()

SESSIONS[expired_hash]["expires_at"] = (
    datetime.now(timezone.utc) - timedelta(minutes=1)
)

# Run cleanup
cleanup_expired_sessions()

# Verify expired session was removed
assert expired_hash not in SESSIONS
print("PASS: Expired session removed")

# Verify valid session still exists
assert get_session(valid_token) is not None
print("PASS: Valid session preserved")