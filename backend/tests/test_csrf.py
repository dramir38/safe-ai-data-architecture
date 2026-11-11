#!/usr/bin/env python3
"""Safe AI CSRF integration tests. Run against a LOCAL, disposable dev instance.

Uses an existing active account. No credentials or tokens are printed or saved.
The suite creates temporary conversations and removes them when finished.
"""

import argparse
import getpass
import os
import sys
import uuid

try:
    import httpx
except ImportError:
    sys.exit("Missing dependency: install with `python3 -m pip install httpx`.")

CSRF_ERROR = "Invalid or missing CSRF token."
ORIGIN_ERROR = "Invalid login request origin."


class Results:
    def __init__(self):
        self.passed = 0
        self.failed = 0
        self.skipped = 0

    def check(self, name, response, expected_status, expected_detail=None):
        actual_status = response.status_code
        detail = None
        if expected_detail is not None:
            try:
                detail = response.json().get("detail")
            except (ValueError, AttributeError):
                pass
        good = (actual_status == expected_status and
                (expected_detail is None or detail == expected_detail))
        if good:
            self.passed += 1
            print(f"  PASS  {name} (HTTP {actual_status})")
        else:
            self.failed += 1
            suffix = f"; detail={detail!r}" if expected_detail is not None else ""
            print(f"  FAIL  {name}: expected HTTP {expected_status}, got {actual_status}{suffix}")
        return good

    def check_value(self, name, good):
        if good:
            self.passed += 1
            print(f"  PASS  {name}")
        else:
            self.failed += 1
            print(f"  FAIL  {name}")
        return good

    def skip(self, name, reason):
        self.skipped += 1
        print(f"  SKIP  {name}: {reason}")


def token_header(token):
    return {"X-CSRF-Token": token}


def get_token(client, results, name):
    response = client.get("/api/csrf-token")
    if not results.check(name, response, 200):
        return None
    try:
        token = response.json().get("csrf_token")
    except (ValueError, AttributeError):
        token = None
    if not results.check_value(f"{name} contains a token", isinstance(token, str) and bool(token)):
        return None
    return token


def login(client, username, password, origin, results, name):
    response = client.post(
        "/api/login",
        json={"username": username, "password": password},
        headers={"Origin": origin},
    )
    return results.check(name, response, 201)


def run(base_url, origin, username, password):
    r = Results()
    test_suffix = uuid.uuid4().hex[:12]
    impossible_user = f"__csrf_nonexistent_{test_suffix}__"
    impossible_conversation = 9223372036854775807
    created_ids = []

    with httpx.Client(base_url=base_url, timeout=15, follow_redirects=False) as primary:
        print("\nLOGIN ORIGIN PROTECTION")
        r.check(
            "Reject untrusted login origin",
            primary.post("/api/login", headers={"Origin": "https://attacker.example"},
                         json={"username": "invalid", "password": "invalid"}),
            403, ORIGIN_ERROR,
        )
        r.check(
            "Reject missing login origin",
            primary.post("/api/login", json={"username": "invalid", "password": "invalid"}),
            403, ORIGIN_ERROR,
        )
        if not login(primary, username, password, origin, r, "Accept valid login"):
            print("\nCould not authenticate. Check your credentials, origin and server URL.")
            return r

        me = primary.get("/api/me")
        if not r.check("Authenticated /api/me", me, 200):
            return r
        account = me.json()
        if account.get("must_change_password"):
            print("\nThis account requires a password change. Finish that before running the suite.")
            return r

        print("\nCSRF ISSUANCE AND CONVERSATION LIFECYCLE")
        csrf = get_token(primary, r, "Issue token for authenticated session")
        if not csrf:
            return r
        created = primary.post("/api/conversations", headers=token_header(csrf))
        if not r.check("Create conversation with valid token", created, 201):
            return r
        try:
            conversation_id = created.json()["conversation_id"]
            created_ids.append(conversation_id)
        except (ValueError, KeyError, TypeError):
            r.check_value("Creation returned conversation_id", False)
            return r

        # Every negative probe below uses an intentionally harmless payload or an
        # impossible resource ID. If a route lacks CSRF protection, it shouldn't
        # change real accounts, passwords, or existing user conversations.
        probes = [
            ("Create conversation", "POST", "/api/conversations", None),
            ("AI query", "POST", "/api/query",
             {"question": "CSRF test", "original_question": "test"}),
            ("Change password", "POST", "/api/change_password",
             {"old_password": "", "new_password": "", "confirm_password": ""}),
            ("Create user", "POST", "/api/add_user",
             {"username": impossible_user, "role": "__invalid_role__"}),
            ("Deactivate user", "POST", "/api/delete_user", {"username": impossible_user}),
            ("Reactivate user", "POST", "/api/activate_user", {"username": impossible_user}),
            ("Change user role", "POST", "/api/change_user_role",
             {"username": impossible_user, "role": "manager"}),
            ("Rename conversation", "PATCH", f"/api/conversations/{impossible_conversation}",
             {"title": "CSRF test"}),
            ("Delete conversation", "DELETE", f"/api/conversations/{impossible_conversation}", None),
            ("Save conversation message", "POST",
             f"/api/conversations/{impossible_conversation}/messages",
             {"role": "user", "content": "CSRF test"}),
        ]

        try:
            print("\nCHECK EVERY STATE-CHANGING ENDPOINT")
            for label, method, path, payload in probes:
                kwargs = {"json": payload} if payload is not None else {}
                missing = primary.request(method, path, **kwargs)
                r.check(f"{label}: missing token", missing, 403, CSRF_ERROR)
                if label == "Create conversation" and missing.status_code == 201:
                    leaked_id = missing.json().get("conversation_id")
                    if leaked_id is not None:
                        created_ids.append(leaked_id)
                invalid = primary.request(method, path,
                                          headers=token_header("not-a-valid-csrf-token"), **kwargs)
                r.check(f"{label}: invalid token", invalid, 403, CSRF_ERROR)

            print("\nVALID SESSION / CSRF REGRESSION")
            rename = primary.patch(f"/api/conversations/{conversation_id}",
                                   headers=token_header(csrf), json={"title": "CSRF regression"})
            r.check("Rename own test conversation", rename, 201)
            message = primary.post(f"/api/conversations/{conversation_id}/messages",
                                   headers=token_header(csrf),
                                   json={"role": "user", "content": "CSRF regression message"})
            r.check("Save message to own test conversation", message, 201)
            read = primary.get(f"/api/conversations/{conversation_id}")
            r.check("Read conversation without CSRF header (GET)", read, 200)

            print("\nSESSION BINDING AND REVOCATION")
            with httpx.Client(base_url=base_url, timeout=15, follow_redirects=False) as secondary:
                if login(secondary, username, password, origin, r, "Create separate session"):
                    other_csrf = get_token(secondary, r, "Issue token for second session")
                    old_cookie = secondary.cookies.get("session")
                    if other_csrf:
                        cross = secondary.post(
                            f"/api/conversations/{impossible_conversation}/messages",
                            headers=token_header(csrf),
                            json={"role": "user", "content": "Cross-session CSRF test"},
                        )
                        r.check("Reject CSRF token from another session", cross, 403, CSRF_ERROR)
                        no_header_logout = secondary.post("/api/logout")
                        r.check("Reject logout without CSRF token", no_header_logout, 403, CSRF_ERROR)
                        logout = secondary.post("/api/logout", headers=token_header(other_csrf))
                        r.check("Allow logout with valid CSRF token", logout, 201)
                        if old_cookie:
                            # A fresh client intentionally resends the revoked cookie.
                            with httpx.Client(base_url=base_url, timeout=15) as revoked:
                                revoked.cookies.set("session", old_cookie)
                                after = revoked.get("/api/csrf-token")
                                r.check("Reject revoked session even with old cookie", after, 401)

            print("\nAUDIT LOG EVIDENCE")
            if account.get("role") == "admin":
                for event in ("csrf_validation", "login_origin_validation"):
                    logs = primary.get("/api/logs", params={"event_type": event, "limit": 100})
                    if r.check(f"Retrieve {event} audit records", logs, 200):
                        events = logs.json().get("logs", [])
                        r.check_value(f"Audit includes blocked {event} event",
                                      any(e.get("event_type") == event and
                                          e.get("status") == "blocked" for e in events))
            else:
                r.skip("Admin audit-log verification", "Account is not an administrator")

        finally:
            print("\nCLEANUP")
            for chat_id in set(created_ids):
                response = primary.delete(f"/api/conversations/{chat_id}",
                                          headers=token_header(csrf))
                r.check(f"Delete temporary conversation {chat_id}", response, 201)
            final_logout = primary.post("/api/logout", headers=token_header(csrf))
            r.check("Revoke primary test session", final_logout, 201)

    return r


def main():
    parser = argparse.ArgumentParser(description="Safe AI local CSRF regression tests")
    parser.add_argument("--url", default=os.getenv("SAFE_AI_URL", "http://localhost:8003"),
                        help="Safe AI base URL (default: http://localhost:8003)")
    parser.add_argument("--origin", help="Allowed login Origin (default: same as --url)")
    parser.add_argument("--username", help="Existing active account username")
    args = parser.parse_args()

    base_url = args.url.rstrip("/")
    origin = (args.origin or base_url).rstrip("/")
    username = args.username or input("Existing active Safe AI username: ").strip()
    if not username:
        sys.exit("A username is required.")
    password = getpass.getpass("Password (hidden): ")
    if not password:
        sys.exit("A password is required.")

    print("WARNING: Run this test only against your OWN local development instance.")
    print(f"Target: {base_url} | Login Origin: {origin}")
    try:
        results = run(base_url, origin, username, password)
    except httpx.HTTPError as exc:
        sys.exit(f"Network/HTTP client error: {type(exc).__name__} (check your backend server)")

    print(f"\nRESULT: {results.passed} passed, {results.failed} failed, {results.skipped} skipped")
    sys.exit(0 if results.failed == 0 else 1)

if __name__ == "__main__":
    main()
