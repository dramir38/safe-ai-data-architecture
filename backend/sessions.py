'''
create session (user id) - generates a secure session token for authenticated users
get and validate session (token) - find the session, confirm it exists, is valid and not expired
revoke session (token) - delete the session when someone logs out
cleanup expired tokens - removed expired sessions from storage
'''
import secrets
import hashlib
from datetime import datetime, timedelta, timezone

# Temporary storage until SQLite
SESSIONS = {}

SESSION_DURATION = timedelta(minutes=30)


def create_session(username: str) -> str:

    # Generate a secure random token
    token = secrets.token_urlsafe(32)

    # Hash the token before storing it
    token_hash = hashlib.sha256(token.encode()).hexdigest()

    # Set the session expiration time
    expires_at = datetime.now(timezone.utc) + SESSION_DURATION

    # Store the session information
    SESSIONS[token_hash] = {
        "username": username,
        "expires_at": expires_at
    }

    # Return the original token
    return token

def get_session(token: str) -> dict | None:

    # Hash the incoming token
    token_hash = hashlib.sha256(token.encode()).hexdigest()

    # Look up the session
    session = SESSIONS.get(token_hash)

    # Check if session exists
    if session is None:
        return None

    # Check if session has expired
    if datetime.now(timezone.utc) >= session["expires_at"]:
        del SESSIONS[token_hash]
        return None

    # Return the valid session
    return session

def revoke_session(token: str) -> None:
    # Hash the incoming token
    token_hash = hashlib.sha256(token.encode()).hexdigest()

    # Checks the token validity then deletes it
    if token_hash in SESSIONS:
        del SESSIONS[token_hash]

def cleanup_expired_sessions() -> None:
    # Sets the current time
    current_time = datetime.now(timezone.utc)

    # Loops through all sessions and deletes any with an expires at date/time preceding the current time.
    for token_hash, session in list(SESSIONS.items()):
        if current_time >= session["expires_at"]:
            del SESSIONS[token_hash]

