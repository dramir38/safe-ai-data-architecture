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

def get_audit_logs(
    limit: int = 50,
    request_id: str | None = None,
    username: str | None = None
) -> list[dict]:

    if not 1 <= limit <= 100:
        raise ValueError("Limit must be between 1 and 100.")

    with closing(get_connection()) as conn:
        cursor = conn.execute(
            """
            SELECT
                audit_logs.*,
                users.username
            FROM audit_logs
            LEFT JOIN users
                ON audit_logs.user_id = users.user_id
            WHERE
                (? IS NULL OR audit_logs.request_id = ?)
                AND
                (? IS NULL OR users.username = ?)
            ORDER BY audit_logs.log_id DESC
            LIMIT ?
            """,
            (request_id, request_id, username, username, limit)
        )

        rows = cursor.fetchall()
        return [dict(row) for row in rows]