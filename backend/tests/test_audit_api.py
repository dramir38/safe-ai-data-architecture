#!/usr/bin/env python3
"""Safe AI local API-level audit regression test.

Uses an existing admin login and a random nonexistent username for a failed login.
Does not change users, roles, or passwords. Adds login/logout audit records.

Run from project root:
    python3 -u backend/tests/test_audit_api.py
"""

import argparse
import getpass
import os
import sys
import uuid
from urllib.parse import urlsplit

try:
    import httpx
except ImportError:
    sys.exit("Missing dependency: install httpx in your active virtual environment.")


class Results:
    def __init__(self):
        self.passed = 0
        self.failed = 0

    def check(self, label, condition, detail=""):
        ok = bool(condition)
        self.passed += int(ok)
        self.failed += int(not ok)
        print(f"  {'PASS' if ok else 'FAIL'}  {label}" +
              (f" — {detail}" if detail else ""), flush=True)
        return ok


def fetch_all_logs(client, **filters):
    """Read paginated audit results, without assuming an API sort order."""
    result = []
    page = 1
    while True:
        response = client.get("/api/logs", params={"limit": 100, "page": page, **filters})
        if response.status_code != 200:
            raise RuntimeError(f"GET /api/logs returned HTTP {response.status_code}: {response.text[:150]}")
        data = response.json()
        chunk = data.get("logs")
        if not isinstance(chunk, list) or not isinstance(data.get("total"), int):
            raise RuntimeError("Audit endpoint returned an unexpected response shape")
        result.extend(chunk)
        if page >= data.get("pages", 1):
            if len(result) != data["total"]:
                raise RuntimeError("Audit pagination did not match total count")
            return result
        page += 1
        if page > 100:
            raise RuntimeError("More than 10,000 matching audit events; test scan limit reached")


def new_records(before, after):
    earlier_ids = {row["log_id"] for row in before}
    return [row for row in after if row.get("log_id") not in earlier_ids]


def logout(client):
    csrf = client.get("/api/csrf-token")
    if csrf.status_code != 200:
        return csrf.status_code
    token = csrf.json().get("csrf_token")
    response = client.post("/api/logout", headers={"X-CSRF-Token": token})
    return response.status_code


def run(url, origin, username, password):
    results = Results()
    with httpx.Client(base_url=url, timeout=25.0, follow_redirects=False) as admin, \
         httpx.Client(base_url=url, timeout=25.0, follow_redirects=False) as second:
        first_logged_in = False
        second_logged_in = False
        try:
            print("\nADMIN LOGIN AND ACCESS", flush=True)
            login = admin.post("/api/login", headers={"Origin": origin},
                               json={"username": username, "password": password})
            if not results.check("Existing administrator can authenticate", login.status_code == 201,
                                 f"HTTP {login.status_code}"):
                return results
            first_logged_in = True

            who = admin.get("/api/me")
            if not results.check("Authenticated identity is admin",
                                 who.status_code == 200 and who.json().get("role") == "admin",
                                 f"HTTP {who.status_code}"):
                return results

            baseline_success = fetch_all_logs(admin, event_type="login", username=username)
            results.check("Admin can filter login events by username",
                          all(item.get("event_type") == "login" for item in baseline_success),
                          f"matching records={len(baseline_success)}")

            print("\nSUCCESSFUL AUTHENTICATION EVENT", flush=True)
            second_login = second.post("/api/login", headers={"Origin": origin},
                                       json={"username": username, "password": password})
            if not results.check("Second successful login returns 201",
                                 second_login.status_code == 201,
                                 f"HTTP {second_login.status_code}"):
                return results
            second_logged_in = True
            after_success = fetch_all_logs(admin, event_type="login", username=username)
            created_success = new_records(baseline_success, after_success)
            matching_success = [row for row in created_success
                                if row.get("event_type") == "login" and row.get("status") == "success"]
            results.check("Successful login creates a login/success audit record",
                          len(after_success) == len(baseline_success) + 1 and len(matching_success) == 1,
                          f"new records={len(created_success)}")

            print("\nFAILED AUTHENTICATION EVENT", flush=True)
            before_failure = fetch_all_logs(admin, event_type="login")
            nonexistent = "audit_missing_" + uuid.uuid4().hex[:12]
            failed_login = admin.post("/api/login", headers={"Origin": origin},
                                      json={"username": nonexistent, "password": "InvalidTestPassword!"})
            results.check("Nonexistent username is denied authentication",
                          failed_login.status_code == 401,
                          f"HTTP {failed_login.status_code}")
            after_failure = fetch_all_logs(admin, event_type="login")
            created_failure = new_records(before_failure, after_failure)
            matching_failure = [row for row in created_failure
                                if row.get("event_type") == "login" and row.get("status") == "failed"]
            results.check("Failed login creates a login/failed audit record",
                          len(after_failure) == len(before_failure) + 1 and len(matching_failure) == 1,
                          f"new records={len(created_failure)}")

            print("\nREQUEST ID AND FILTER VALIDATION", flush=True)
            event = matching_success[0] if matching_success else (
                matching_failure[0] if matching_failure else None)
            if event is None:
                results.check("A newly created record has a request ID", False,
                              "no new matching login audit record")
            else:
                rid = event.get("request_id")
                results.check("A newly created record has a request ID",
                              isinstance(rid, str) and len(rid) > 0)
                if rid:
                    traced = fetch_all_logs(admin, request_id=rid)
                    results.check("Audit API filters by exact request ID",
                                  bool(traced) and all(row.get("request_id") == rid for row in traced)
                                  and any(row.get("log_id") == event.get("log_id") for row in traced),
                                  f"matches={len(traced)}")
                    filtered = fetch_all_logs(admin, request_id=rid, event_type="login", username=username)
                    if event in matching_success:
                        results.check("Combined request ID, event type and username filters",
                                      any(row.get("log_id") == event.get("log_id") for row in filtered))
                    else:
                        print("  SKIP  Combined username filter (failed login has no user ID)", flush=True)

            nonexistent_rid = str(uuid.uuid4())
            not_found = fetch_all_logs(admin, request_id=nonexistent_rid)
            results.check("Unknown request ID returns no audit records", len(not_found) == 0)

            print("\nAUDIT ENDPOINT AUTHORIZATION", flush=True)
            with httpx.Client(base_url=url, timeout=25.0) as anonymous:
                response = anonymous.get("/api/logs")
            results.check("Unauthenticated user cannot read audit logs",
                          response.status_code in (401, 403), f"HTTP {response.status_code}")
        finally:
            print("\nCLEANUP", flush=True)
            if second_logged_in:
                try:
                    status = logout(second)
                    results.check("Second test session logged out", status == 201, f"HTTP {status}")
                except (httpx.HTTPError, ValueError, KeyError) as error:
                    results.check("Second test session logged out", False, str(error))
            if first_logged_in:
                try:
                    status = logout(admin)
                    results.check("Primary test session logged out", status == 201, f"HTTP {status}")
                except (httpx.HTTPError, ValueError, KeyError) as error:
                    results.check("Primary test session logged out", False, str(error))
    return results


def main():
    parser = argparse.ArgumentParser(description="Local Safe AI audit API regression tests")
    parser.add_argument("--url", default=os.getenv("SAFE_AI_URL", "http://localhost:8003"))
    parser.add_argument("--origin", help="Allowed frontend Origin; defaults to --url")
    args = parser.parse_args()
    url = args.url.rstrip("/")
    origin = args.origin or url
    if urlsplit(url).hostname not in ("localhost", "127.0.0.1"):
        sys.exit("Safety check: this test only runs against localhost/127.0.0.1")
    username = input("Existing Safe AI administrator username: ").strip()
    password = getpass.getpass("Password (hidden): ")
    if not username or not password:
        sys.exit("Both username and password are required")
    print("WARNING: Local development only. This adds login/logout audit records.", flush=True)
    print(f"Target: {url} | Account: {username}", flush=True)
    try:
        results = run(url, origin, username, password)
    except (httpx.HTTPError, ValueError, KeyError, RuntimeError) as error:
        print(f"\nTEST ABORTED: {error}", flush=True)
        sys.exit(1)
    print(f"\nRESULT: {results.passed} passed, {results.failed} failed", flush=True)
    sys.exit(1 if results.failed else 0)


if __name__ == "__main__":
    main()
