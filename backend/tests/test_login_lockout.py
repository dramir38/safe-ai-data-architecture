"""Live lockout regression test. Run inside the backend container.

Uses a unique disposable account; disables it and revokes sessions on exit.
Does not restart the backend or alter any existing account.
"""
import secrets
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timedelta, timezone

import requests

from auth import hash_password
from sessions import create_session, LoginLockedError, revoke_all_user_sessions
from sqlite_db import get_connection
from users import add_user, admin_reset_password, activate_user, delete_user, get_user_id

BASE_URL = "http://127.0.0.1:8003"
ORIGIN = "http://localhost:8003"
USERNAME = "lockout_test_" + secrets.token_hex(4)
PASSWORD = "Lockout-" + secrets.token_urlsafe(16)
WRONG_PASSWORD = PASSWORD + "-incorrect"


def state():
    with closing(get_connection()) as conn:
        row = conn.execute(
            "SELECT failed_login_attempts, locked_until FROM users WHERE username = ?",
            (USERNAME,),
        ).fetchone()
        assert row is not None, "Test account missing"
        return row["failed_login_attempts"], row["locked_until"]


def login(password, expected):
    response = requests.post(
        BASE_URL + "/api/login",
        json={"username": USERNAME, "password": password},
        headers={"Origin": ORIGIN},
        timeout=30,
    )
    assert response.status_code == expected, (
        f"Expected HTTP {expected}, received {response.status_code}: {response.text}"
    )
    if expected == 401:
        assert response.json().get("detail") == "Invalid username or password."
        assert "session" not in response.cookies, "Rejected login issued a session"
    elif expected == 201:
        assert response.json().get("authenticated") is True
        assert response.cookies.get("session"), "Successful login issued no session"
    return response


def check(condition, description):
    assert condition, description
    print("PASS:", description, flush=True)


def fail_times(count):
    for _ in range(count):
        login(WRONG_PASSWORD, 401)


def run():
    password_hash = hash_password(PASSWORD)
    add_user(USERNAME, password_hash, "user")
    user_id = None
    try:
        user_id = get_user_id(USERNAME)
        assert user_id is not None
        # Keep this account focused on login rather than the first-login workflow.
        with closing(get_connection()) as conn, conn:
            conn.execute("UPDATE users SET must_change_password = 0 WHERE user_id = ?", (user_id,))

        login(PASSWORD, 201)
        check(state() == (0, None), "Normal login succeeds")

        for attempts in range(1, 5):
            login(WRONG_PASSWORD, 401)
            check(state() == (attempts, None), f"Failed attempt {attempts} increments counter without locking")
        login(PASSWORD, 201)
        check(state() == (0, None), "Successful login clears failed attempts")

        fail_times(4)
        before = datetime.now(timezone.utc)
        login(WRONG_PASSWORD, 401)
        after = datetime.now(timezone.utc)
        attempts, locked_until = state()
        check(attempts == 5 and locked_until is not None, "Fifth failure locks account")
        expiry = datetime.fromisoformat(locked_until)
        check(before + timedelta(minutes=15) <= expiry <= after + timedelta(minutes=15), "Lockout lasts 15 minutes")

        login(PASSWORD, 401)
        check(state() == (5, locked_until), "Correct password rejected during lockout")
        login(WRONG_PASSWORD, 401)
        check(state() == (5, locked_until), "Further failures do not extend lockout")

        # Simulate a verified credential reaching session creation after another
        # request has already locked the account.
        try:
            create_session(USERNAME, password_hash)
        except LoginLockedError:
            print("PASS: Session creation rechecks active lockout", flush=True)
        else:
            raise AssertionError("Session creation bypassed active lockout")

        # Expire only the disposable account; no 15-minute wait required.
        with closing(get_connection()) as conn, conn:
            conn.execute(
                "UPDATE users SET locked_until = ? WHERE user_id = ?",
                ((datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat(), user_id),
            )
        login(WRONG_PASSWORD, 401)
        check(state() == (1, None), "Expired lockout starts a new failed-attempt cycle")
        login(PASSWORD, 201)
        check(state() == (0, None), "Correct login succeeds after expiration")

        fail_times(3)
        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(lambda _: login(WRONG_PASSWORD, 401), range(2)))
        attempts, locked_until = state()
        check(attempts == 5 and locked_until is not None, "Concurrent failures reach threshold without losing an increment")

        # Direct helper tests, not HTTP administrator endpoint tests.
        new_password = "Reset-" + secrets.token_urlsafe(16)
        admin_reset_password(USERNAME, hash_password(new_password))
        check(state() == (0, None), "Administrator password reset clears lockout")
        result = login(new_password, 201)
        check(result.json().get("must_change_password") is True, "Reset password still requires mandatory change")
        for _ in range(5):
            login(new_password + "-incorrect", 401)
        check(state()[0] == 5 and state()[1] is not None, "Reset account can be locked again")
        delete_user(USERNAME)
        activate_user(USERNAME)
        check(state() == (0, None), "Account reactivation clears lockout")

        with closing(get_connection()) as conn:
            count = conn.execute(
                "SELECT COUNT(*) FROM audit_logs WHERE user_id = ? AND event_type = 'login_lockout' AND status = 'blocked'",
                (user_id,),
            ).fetchone()[0]
        check(count > 0, "Blocked lockout attempts appear in audit logs")
        print("\nALL LOCKOUT TESTS PASSED", flush=True)
    finally:
        # Preserve audit attribution but remove access and active dashboard listing.
        # The account is known to have been created by this run.
        with closing(get_connection()) as conn, conn:
            conn.execute("UPDATE users SET is_active = 0 WHERE username = ?", (USERNAME,))
        if user_id is not None:
            revoke_all_user_sessions(user_id)
        print(f"Test account disabled: {USERNAME}", flush=True)


if __name__ == "__main__":
    run()
