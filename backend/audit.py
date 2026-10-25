import uuid
import json

from datetime import datetime, timezone
from contextlib import closing
from sqlite_db import get_connection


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

    # Generate a request ID if one wasn't supplied
    if request_id is None:
        request_id = str(uuid.uuid4())

    # Generate event timestamp
    timestamp = datetime.now(timezone.utc).isoformat()

    # Convert referenced tables into JSON
    tables_json = (
        json.dumps(tables_referenced)
        if tables_referenced is not None
        else None
    )

    # Convert response status into SQLite-compatible integer
    response_value = (
        int(response_sent)
        if response_sent is not None
        else None
    )

    with closing(get_connection()) as conn:
        with conn:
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

    return request_id

def _audit_where(
    request_id: str | None = None,
    username: str | None = None,
    event_type: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
) -> tuple[str, list]:
    clauses = []
    params = []

    if request_id:
        clauses.append('a.request_id = ?')
        params.append(request_id)

    if username:
        # Names of deleted accounts are unavailable after the LEFT JOIN.
        # These are displayed as "User #<id>" in the frontend.
        clauses.append('''
            COALESCE(u.username,
                CASE WHEN a.user_id IS NULL THEN 'System'
                     ELSE 'User #' || a.user_id END) = ?
        ''')
        params.append(username)

    if event_type:
        clauses.append('a.event_type = ?')
        params.append(event_type)

    # SQLite date() interprets timestamp offsets and compares calendar days in UTC.
    # Both endpoints are inclusive. This accepts the ISO timestamps in audit_logs.
    if start_date:
        clauses.append('date(a.timestamp) >= ?')
        params.append(start_date)
    if end_date:
        clauses.append('date(a.timestamp) <= ?')
        params.append(end_date)

    return ('WHERE ' + ' AND '.join(clauses) if clauses else ''), params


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
    if not 1 <= limit <= 100:
        raise ValueError('Limit must be between 1 and 100.')
    if offset < 0:
        raise ValueError('Offset must not be negative.')

    where, params = _audit_where(request_id, username, event_type, start_date, end_date)
    with closing(get_connection()) as conn:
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
    return [dict(row) for row in rows]


def count_audit_logs(
    request_id: str | None = None,
    username: str | None = None,
    event_type: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
) -> int:
    where, params = _audit_where(request_id, username, event_type, start_date, end_date)
    with closing(get_connection()) as conn:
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


def get_audit_log_filter_options() -> dict:
    # Use the entire audit history, not only the current 50 records.
    with closing(get_connection()) as conn:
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
        type_rows = conn.execute('''
            SELECT DISTINCT event_type
            FROM audit_logs
            WHERE event_type IS NOT NULL AND event_type <> ''
            ORDER BY event_type COLLATE NOCASE
        ''').fetchall()
    return {
        'users': [row[0] for row in user_rows if row[0]],
        'event_types': [row[0] for row in type_rows],
    }