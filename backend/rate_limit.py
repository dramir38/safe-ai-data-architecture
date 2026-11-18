# SQLite-based rate limiting for individual users and API endpoints.

import time
from contextlib import closing

from sqlite_db import get_connection


# Enforce a fixed-window request limit for a specific user and endpoint.
def check_rate_limit(
    user_id: int,
    endpoint: str,
    limit: int = 5,
    window_seconds: int = 60
) -> int:
    """
    Return 0 if the request is allowed.
    Return the number of seconds until the user can retry if rate limited.
    """

    # Prevent invalid rate limit configurations.
    if limit < 1 or window_seconds < 1:
        raise ValueError("Invalid rate limit configuration.")

    # Use the current Unix timestamp to track the request window.
    now = int(time.time())

    with closing(get_connection()) as conn:
        with conn:

            # Acquire a write lock before reading and updating the counter.
            # This prevents concurrent requests from bypassing the limit
            # by reading the same request count before it is updated.
            conn.execute("BEGIN IMMEDIATE")

            # Retrieve the counter associated with this user and endpoint.
            row = conn.execute(
                """
                SELECT window_start, request_count
                FROM api_rate_limits
                WHERE user_id = ? AND endpoint = ?
                """,
                (user_id, endpoint)
            ).fetchone()

            # If no counter exists, initialize a new time window
            # and count the current request as the first request.
            if row is None:
                conn.execute(
                    """
                    INSERT INTO api_rate_limits
                    (user_id, endpoint, window_start, request_count)
                    VALUES (?, ?, ?, 1)
                    """,
                    (user_id, endpoint, now)
                )
                return 0

            # Calculate the time elapsed since the current window began.
            elapsed = now - row["window_start"]

            # If the time window has expired, start a new window
            # and reset the counter to include the current request.
            if elapsed >= window_seconds:
                conn.execute(
                    """
                    UPDATE api_rate_limits
                    SET window_start = ?, request_count = 1
                    WHERE user_id = ? AND endpoint = ?
                    """,
                    (now, user_id, endpoint)
                )
                return 0

            # Reject requests that exceed the configured limit.
            # Return the remaining time without incrementing the counter
            # or extending the current window.
            if row["request_count"] >= limit:
                return max(1, window_seconds - elapsed)

            # The request is within the limit. Increment the counter
            # while preserving the original window start time.
            conn.execute(
                """
                UPDATE api_rate_limits
                SET request_count = request_count + 1
                WHERE user_id = ? AND endpoint = ?
                """,
                (user_id, endpoint)
            )

    return 0