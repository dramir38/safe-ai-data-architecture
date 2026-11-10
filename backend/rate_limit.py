
import time
from contextlib import closing

from sqlite_db import get_connection


def check_rate_limit(
    user_id: int,
    endpoint: str,
    limit: int = 5,
    window_seconds: int = 60
) -> int:
    """
    Return 0 if allowed.
    Return seconds until retry if rate limited.
    """

    if limit < 1 or window_seconds < 1:
        raise ValueError("Invalid rate limit configuration.")

    now = int(time.time())

    with closing(get_connection()) as conn:
        with conn:
            # Lock before reading and updating the counter.
            conn.execute("BEGIN IMMEDIATE")

            row = conn.execute(
                """
                SELECT window_start, request_count
                FROM api_rate_limits
                WHERE user_id = ? AND endpoint = ?
                """,
                (user_id, endpoint)
            ).fetchone()

            # First request: create the counter.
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

            # Time window expired: reset the counter.
            elapsed = now - row["window_start"]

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

            # Limit reached: reject without incrementing.
            if row["request_count"] >= limit:
                return max(1, window_seconds - elapsed)

            # Request allowed: increment counter.
            conn.execute(
                """
                UPDATE api_rate_limits
                SET request_count = request_count + 1
                WHERE user_id = ? AND endpoint = ?
                """,
                (user_id, endpoint)
            )

    return 0