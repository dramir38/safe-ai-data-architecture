import uuid
import json

from datetime import datetime, timezone
from contextlib import closing
from sqlite_db import get_connection


# Record application and security events in the audit log.
# Events associated with the same request share a request ID,
# allowing administrators to trace activity across the system.
def log_event(
    event_type: str,
    status: str,
    user_id: int | None = None,
    request_id: str | None = None,
    reason: str | None = None,
    user_question: str | None = None,
    generated_sql: str | None = None,
    tables_referenced: list[str] | None = None,
    row_count: int | None = None,
    execution_time_ms: float | None = None,
    response_sent: bool | None = None
) -> str:

    # Generate a unique request ID if one was not supplied.
    if request_id is None:
        request_id = str(uuid.uuid4())

    # Store timestamps in UTC for consistent event tracking.
    timestamp = datetime.now(timezone.utc).isoformat()

    # Serialize referenced tables into JSON for SQLite storage.
    tables_json = (
        json.dumps(tables_referenced)
        if tables_referenced is not None
        else None
    )

    # Convert the boolean response status into a SQLite-compatible
    # integer while preserving NULL when no status is provided.
    response_value = (
        int(response_sent)
        if response_sent is not None
        else None
    )

    # Automatically close the database connection after use.
    with closing(get_connection()) as conn:

        # Commit the transaction on success or roll it back on failure.
        with conn:

            # Use a parameterized query to safely insert audit data.
            conn.execute(
                """
                INSERT INTO audit_logs
                (
                    request_id, user_id, timestamp,
                    event_type, status, reason,
                    user_question, generated_sql,
                    tables_referenced, row_count,
                    execution_time_ms, response_sent
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    request_id,
                    user_id,
                    timestamp,
                    event_type,
                    status,
                    reason,
                    user_question,
                    generated_sql,
                    tables_json,
                    row_count,
                    execution_time_ms,
                    response_value
                )
            )

    # Return the request ID for use in subsequent related events.
    return request_id


# Build the SQL WHERE clause used to filter audit records.
# Keeping this logic in a shared function ensures that log retrieval
# and record counts use the same filtering criteria.
def _audit_where(
    request_id: str | None = None,
    username: str | None = None,
    event_type: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
) -> tuple[str, list]:

    # Store SQL conditions separately from their parameter values.
    clauses = []
    params = []

    # Filter events associated with a specific request.
    if request_id:
        clauses.append('a.request_id = ?')
        params.append(request_id)

    if username:
        # Names of deleted accounts are unavailable after the LEFT JOIN.
        # Display these accounts as "User #<id>" and events without an
        # associated user as "System".
        clauses.append('''
            COALESCE(u.username,
                CASE WHEN a.user_id IS NULL THEN 'System'
                     ELSE 'User #' || a.user_id END) = ?
        ''')
        params.append(username)

    if event_type:
        clauses.append('a.event_type = ?')
        params.append(event_type)

    # Filter records by calendar date in UTC.
    # Both the starting and ending dates are inclusive.
    if start_date:
        clauses.append('date(a.timestamp) >= ?')
        params.append(start_date)
    if end_date:
        clauses.append('date(a.timestamp) <= ?')
        params.append(end_date)

    # Combine active filters using AND and return their parameter values.
    # Return an empty WHERE clause when no filters are provided.
    return ('WHERE ' + ' AND '.join(clauses) if clauses else ''), params


# Retrieve audit records for display in the administrative logging interface.
# Supports filtering and pagination to limit the number of records
# returned in a single request.
def get_audit_logs(
    limit: int = 50,
    request_id: str | None = None,
    username: str | None = None,
    *,
    offset: int = 0,
    event_type: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
) -> list[dict]:

    # Validate pagination parameters before querying the database.
    if not 1 <= limit <= 100:
        raise ValueError('Limit must be between 1 and 100.')
    if offset < 0:
        raise ValueError('Offset must not be negative.')

    # Build the WHERE clause using the supplied filters.
    where, params = _audit_where(request_id, username, event_type, start_date, end_date)

    with closing(get_connection()) as conn:

        # Retrieve the most recently inserted records first.
        # The LEFT JOIN preserves audit records even when an associated
        # user account no longer exists.
        # Filter values remain parameterized to prevent SQL injection.
        rows = conn.execute(
            f'''
            SELECT a.*, u.username
            FROM audit_logs AS a
            LEFT JOIN users AS u ON a.user_id = u.user_id
            {where}
            ORDER BY a.log_id DESC
            LIMIT ? OFFSET ?
            ''',
            (*params, limit, offset),
        ).fetchall()

    # Convert SQLite rows into dictionaries for API responses.
    return [dict(row) for row in rows]


# Count all audit records matching the supplied filters.
# The frontend uses this count to support pagination.
def count_audit_logs(
    request_id: str | None = None,
    username: str | None = None,
    event_type: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
) -> int:

    # Apply the same filtering logic used when retrieving audit records.
    where, params = _audit_where(request_id, username, event_type, start_date, end_date)

    with closing(get_connection()) as conn:

        # Count matching records without retrieving their contents.
        row = conn.execute(
            f'''
            SELECT COUNT(*)
            FROM audit_logs AS a
            LEFT JOIN users AS u ON a.user_id = u.user_id
            {where}
            ''',
            params,
        ).fetchone()

    return int(row[0])


# Retrieve available usernames and event types for the audit log filters.
def get_audit_log_filter_options() -> dict:

    # Use the entire audit history rather than only the current page.
    with closing(get_connection()) as conn:

        # Retrieve unique usernames, including deleted accounts
        # and system-generated events.
        user_rows = conn.execute('''
            SELECT DISTINCT COALESCE(
                u.username,
                CASE WHEN a.user_id IS NULL THEN 'System'
                     ELSE 'User #' || a.user_id END
            ) AS name
            FROM audit_logs AS a
            LEFT JOIN users AS u ON a.user_id = u.user_id
            ORDER BY name COLLATE NOCASE
        ''').fetchall()

        # Retrieve unique event types, excluding NULL and empty values.
        type_rows = conn.execute('''
            SELECT DISTINCT event_type
            FROM audit_logs
            WHERE event_type IS NOT NULL AND event_type <> ''
            ORDER BY event_type COLLATE NOCASE
        ''').fetchall()

    # Return the available filter options to the frontend.
    return {
        'users': [row[0] for row in user_rows if row[0]],
        'event_types': [row[0] for row in type_rows],
    }

# Retrieve aggregated AI request metrics for the manager dashboard.
# Group audit events by request ID to avoid counting individual
# processing events as separate requests.
def get_dashboard_metrics() -> dict:

    with closing(get_connection()) as conn:

        row = conn.execute("""
            WITH request_outcomes AS (
                SELECT
                    request_id,
                    MAX(CASE
                        WHEN event_type = 'security_validation'
                             AND status = 'allowed'
                        THEN 1 ELSE 0
                    END) AS approved,
                    MAX(CASE
                        WHEN event_type = 'security_validation'
                             AND status = 'blocked'
                        THEN 1 ELSE 0
                    END) AS blocked
                FROM audit_logs
                WHERE request_id IS NOT NULL
                  AND event_type IN (
                      'query_received',
                      'security_validation'
                  )
                GROUP BY request_id
                HAVING MAX(CASE
                    WHEN event_type = 'query_received'
                         AND status = 'received'
                    THEN 1 ELSE 0
                END) = 1
            )
            SELECT
                COUNT(*) AS total_requests,
                COUNT(CASE
                    WHEN approved = 1 AND blocked = 0 THEN 1
                END) AS approved_requests,
                COUNT(CASE
                    WHEN blocked = 1 THEN 1
                END) AS blocked_requests
            FROM request_outcomes
        """).fetchone()

    # Extract request counts.
    total = int(row["total_requests"])
    approved = int(row["approved_requests"])
    blocked = int(row["blocked_requests"])

    # Account for requests without a recorded security decision.
    other = total - approved - blocked

    # Calculate percentages while avoiding division by zero.
    approval_rate = round(approved / total * 100, 1) if total else 0.0
    blocked_rate = round(blocked / total * 100, 1) if total else 0.0

    return {
        "total_requests": total,
        "approved_requests": approved,
        "blocked_requests": blocked,
        "other_requests": other,
        "approval_rate": approval_rate,
        "blocked_rate": blocked_rate
    }