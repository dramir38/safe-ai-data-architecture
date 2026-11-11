#!/usr/bin/env python3
"""Safe AI API rate-limit integration tests for a LOCAL development backend.

Checks /api/query's per-user 5-request/60-second fixed-window policy,
CSRF precedence, Retry-After, audit logging, and shared quota across sessions.

Uses an EXISTING account. Never creates users, changes passwords, or submits SQL.
The ambiguous test question should be resolved without running Ollama inference.
Do not run this against a production instance: it consumes a user's query quota
and adds audit records. The script revokes its own sessions during cleanup.

Run from project root:
    python3 -u backend/tests/test_rate_limit.py
Optionally test the window reset (waits until Retry-After passes):
    python3 -u backend/tests/test_rate_limit.py --check-reset
"""

import argparse
import getpass
import os
import sys
import time
from urllib.parse import urlsplit

try:
    import httpx
except ImportError:
    sys.exit("Missing dependency: run `python3 -m pip install httpx`.")

LIMIT = 5
WINDOW_SECONDS = 60
TEST_QUESTION = "show me the top 10 films"  # known ambiguity: no SQL needed


class Report:
    def __init__(self):
        self.passed = 0
        self.failed = 0
        self.skipped = 0

    def check(self, label, ok, detail=""):
        self.passed += bool(ok)
        self.failed += not bool(ok)
        print(f"  {'PASS' if ok else 'FAIL'}  {label}{' — ' + detail if detail else ''}", flush=True)
        return bool(ok)

    def skip(self, label, reason):
        self.skipped += 1
        print(f"  SKIP  {label}: {reason}", flush=True)


def csrf_token(client):
    response = client.get("/api/csrf-token")
    if response.status_code != 200:
        raise RuntimeError(f"CSRF token endpoint returned HTTP {response.status_code}")
    value = response.json().get("csrf_token")
    if not isinstance(value, str) or not value:
        raise RuntimeError("CSRF response did not contain a valid token")
    return value


def submit_query(client, token):
    return client.post(
        "/api/query",
        headers={"X-CSRF-Token": token},
        json={"question": TEST_QUESTION},
    )


def retry_seconds(response):
    raw = response.headers.get("Retry-After")
    if raw is None or not raw.isdecimal():
        return None
    return int(raw)


def audit_total(client, username):
    response = client.get("/api/logs", params={
        "event_type": "api_rate_limit", "username": username, "limit": 1
    })
    if response.status_code != 200:
        raise RuntimeError(f"Audit endpoint returned HTTP {response.status_code}")
    total = response.json().get("total")
    if not isinstance(total, int):
        raise RuntimeError("Audit endpoint returned no numeric event count")
    return total


def logout(client, token):
    # Session cleanup should work even if /api/query's quota has been reached.
    return client.post("/api/logout", headers={"X-CSRF-Token": token})


def run(url, origin, username, password, check_reset):
    report = Report()
    with httpx.Client(base_url=url, timeout=25, follow_redirects=False) as primary:
        print("\nAUTHENTICATION AND CSRF", flush=True)
        login = primary.post("/api/login", headers={"Origin": origin}, json={
            "username": username, "password": password
        })
        if not report.check("Log in with existing account", login.status_code == 201,
                            f"HTTP {login.status_code}"):
            return report

        token = None
        try:
            me = primary.get("/api/me")
            if not report.check("Read authenticated identity", me.status_code == 200,
                                f"HTTP {me.status_code}"):
                return report
            details = me.json()
            if details.get("must_change_password"):
                report.check("Account is ready for queries", False,
                             "finish the required password change first")
                return report

            token = csrf_token(primary)
            report.check("Get session-bound CSRF token", True, "HTTP 200")

            print("\nSECURITY CHECKS (must not consume query allowance)", flush=True)
            missing = primary.post("/api/query", json={"question": TEST_QUESTION})
            report.check("Reject query without CSRF", missing.status_code == 403,
                         f"HTTP {missing.status_code}")
            invalid = primary.post("/api/query", headers={"X-CSRF-Token": "invalid"},
                                   json={"question": TEST_QUESTION})
            report.check("Reject query with invalid CSRF", invalid.status_code == 403,
                         f"HTTP {invalid.status_code}")

            is_admin = details.get("role") == "admin"
            before_audit = None
            if is_admin:
                try:
                    before_audit = audit_total(primary, username)
                except (RuntimeError, ValueError, httpx.HTTPError) as exc:
                    report.skip("Compare rate-limit audit counts", str(exc))

            print(f"\nAPI QUERY LIMIT ({LIMIT} per {WINDOW_SECONDS} seconds)", flush=True)
            responses = []
            for number in range(1, LIMIT + 2):
                response = submit_query(primary, token)
                responses.append(response)
                print(f"  Request {number}: HTTP {response.status_code}"
                      + (f" | Retry-After: {response.headers['Retry-After']}"
                         if 'Retry-After' in response.headers else ""), flush=True)
                if response.status_code not in (201, 429):
                    report.check(f"Request {number} has expected status family", False,
                                 f"unexpected HTTP {response.status_code}")
                    break

            statuses = [r.status_code for r in responses]
            if statuses == [201] * LIMIT + [429]:
                report.check("Exactly five allowed, sixth blocked", True)
            elif statuses and 429 in statuses and all(s in (201, 429) for s in statuses):
                first_block = statuses.index(429)
                if all(status == 429 for status in statuses[first_block:]):
                    report.skip("Fresh-window exact five-then-429 count",
                                "this account used some quota before the test; retry after 60 seconds")
                    report.check("Requests over the remaining quota are blocked", True)
                else:
                    report.check("No new requests allowed after 429 within the window", False,
                                 f"statuses={statuses}")
            else:
                report.check("Query limiter rejects requests", False,
                             f"statuses={statuses}")

            blocked = next((response for response in responses if response.status_code == 429), None)
            if blocked is None:
                report.skip("Retry-After header", "no 429 received")
            else:
                seconds = retry_seconds(blocked)
                report.check("429 includes valid Retry-After header",
                             seconds is not None and 1 <= seconds <= WINDOW_SECONDS,
                             f"Retry-After={blocked.headers.get('Retry-After')!r}")
                try:
                    detail = blocked.json().get("detail", "")
                except (ValueError, AttributeError):
                    detail = ""
                report.check("429 includes understandable error",
                             isinstance(detail, str) and "too many" in detail.lower())

                print("\nSHARED QUOTA ACROSS TWO SESSIONS", flush=True)
                with httpx.Client(base_url=url, timeout=25, follow_redirects=False) as second:
                    second_login = second.post("/api/login", headers={"Origin": origin}, json={
                        "username": username, "password": password
                    })
                    if report.check("Second login for same user", second_login.status_code == 201,
                                    f"HTTP {second_login.status_code}"):
                        second_token = None
                        try:
                            second_token = csrf_token(second)
                            response = submit_query(second, second_token)
                            report.check("Second session cannot bypass user quota",
                                         response.status_code == 429,
                                         f"HTTP {response.status_code}")
                        finally:
                            if second_token:
                                result = logout(second, second_token)
                                report.check("Revoke second test session", result.status_code == 201,
                                             f"HTTP {result.status_code}")

            print("\nAUDIT LOG EVIDENCE", flush=True)
            if is_admin and before_audit is not None and blocked is not None:
                try:
                    after_audit = audit_total(primary, username)
                    report.check("Blocked requests added audit event(s)",
                                 after_audit > before_audit,
                                 f"before={before_audit}, after={after_audit}")
                except (RuntimeError, ValueError, httpx.HTTPError) as exc:
                    report.check("Read API rate-limit audit log", False, str(exc))
            else:
                report.skip("Audit log check", "requires admin account and a blocked request")

            print("\nWINDOW EXPIRATION", flush=True)
            if not check_reset:
                report.skip("Verify reset after Retry-After", "run with --check-reset to test")
            elif blocked is None or retry_seconds(blocked) is None:
                report.skip("Verify reset after Retry-After", "no valid 429 Retry-After received")
            else:
                wait = max(1, retry_seconds(blocked) + 1)
                print(f"  Waiting {wait}s for the fixed window to expire...", flush=True)
                time.sleep(wait)
                response = submit_query(primary, token)
                report.check("Request allowed after window expires",
                             response.status_code == 201, f"HTTP {response.status_code}")
        finally:
            if token:
                print("\nCLEANUP", flush=True)
                try:
                    result = logout(primary, token)
                    report.check("Revoke primary test session", result.status_code == 201,
                                 f"HTTP {result.status_code}")
                except httpx.HTTPError as exc:
                    report.check("Revoke primary test session", False, type(exc).__name__)


    return report


def main():
    parser = argparse.ArgumentParser(description="Safe AI LOCAL rate-limit integration tests")
    parser.add_argument("--url", default=os.getenv("SAFE_AI_URL", "http://localhost:8003"))
    parser.add_argument("--origin", help="Allowed Origin (default: --url)")
    parser.add_argument("--username", help="Existing active username (prompt if omitted)")
    parser.add_argument("--check-reset", action="store_true",
                        help="Wait for Retry-After and verify a new request succeeds")
    args = parser.parse_args()

    url = args.url.rstrip("/")
    host = urlsplit(url).hostname
    if host not in ("localhost", "127.0.0.1", "::1"):
        sys.exit("For safety this suite only runs against localhost/127.0.0.1.")
    origin = (args.origin or url).rstrip("/")
    username = args.username or input("Existing active Safe AI username: ").strip()
    if not username:
        sys.exit("Username is required.")
    password = getpass.getpass("Password (hidden): ")
    if not password:
        sys.exit("Password is required.")

    print("WARNING: Local development only. Test requests consume API quota and write audit logs.")
    print(f"Target: {url} | Account: {username}", flush=True)
    try:
        results = run(url, origin, username, password, args.check_reset)
    except (httpx.HTTPError, RuntimeError, ValueError) as exc:
        sys.exit(f"Test runner could not finish: {type(exc).__name__}: {exc}")
    print(f"\nRESULT: {results.passed} passed, {results.failed} failed, {results.skipped} skipped")
    sys.exit(0 if results.failed == 0 else 1)


if __name__ == "__main__":
    main()
