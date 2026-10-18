import sys
import tempfile
import json
from pathlib import Path
from unittest.mock import patch
from contextlib import closing
from datetime import datetime

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import sqlite_db
from sqlite_db import initialize_database, get_connection
from audit import log_event


with tempfile.TemporaryDirectory() as temp_dir:

    test_db = Path(temp_dir) / "test.db"

    # Initialize the temporary database
    initialize_database(test_db)

    with patch.object(sqlite_db, "DB_PATH", test_db):

        # Test 1: Create an audit event
        request_id = log_event(
            event_type="query_received",
            status="received",
            user_question="Show me the top 10 films"
        )

        assert isinstance(request_id, str)
        assert len(request_id) > 0

        print("PASS: Request ID generated successfully")

        # Test 2: Record another event with the same request ID
        log_event(
            event_type="sql_generated",
            status="success",
            request_id=request_id,
            generated_sql="SELECT title FROM film LIMIT 10"
        )

        print("PASS: Second event recorded")

        # Test 3: Retrieve saved events from SQLite
        with closing(get_connection()) as conn:
            cursor = conn.execute(
                """
                SELECT *
                FROM audit_logs
                WHERE request_id = ?
                ORDER BY log_id
                """,
                (request_id,)
            )

            logs = cursor.fetchall()

            assert len(logs) == 2

            assert logs[0]["event_type"] == "query_received"
            assert logs[0]["status"] == "received"
            assert logs[0]["user_question"] == "Show me the top 10 films"

            assert logs[1]["event_type"] == "sql_generated"
            assert logs[1]["status"] == "success"
            assert logs[1]["generated_sql"] == "SELECT title FROM film LIMIT 10"

            # Verify both events have the same request ID
            assert logs[0]["request_id"] == logs[1]["request_id"]

            # Verify timestamps are present and valid
            for log in logs:
                assert datetime.fromisoformat(log["timestamp"])

            print("PASS: Audit events retrieved and verified")

            # Test extended audit logging
            test_request_id = log_event(
                event_type="security_validation",
                status="allowed",
                reason="Query passed security validation.",
                tables_referenced=["film"],
                row_count=10,
                execution_time_ms=42.7,
                response_sent=True
            )

            with closing(get_connection()) as conn:
                log = conn.execute(
                    """
                    SELECT *
                    FROM audit_logs
                    WHERE request_id = ?
                    """,
                    (test_request_id,)
                ).fetchone()

                assert log is not None
                assert json.loads(log["tables_referenced"]) == ["film"]
                assert log["row_count"] == 10
                assert log["execution_time_ms"] == 42.7
                assert log["response_sent"] == 1

            print("PASS: Extended audit fields saved correctly")

print("All audit logging tests passed!")