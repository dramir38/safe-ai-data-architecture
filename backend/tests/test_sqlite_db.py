import sys
import tempfile
from pathlib import Path
from contextlib import closing

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlite_db import get_connection, initialize_database


with tempfile.TemporaryDirectory() as temp_dir:

    test_db = Path(temp_dir) / "test.db"

    initialize_database(test_db)

    with closing(get_connection(test_db)) as conn:

        cursor = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )

        tables = {row["name"] for row in cursor.fetchall()}

        assert "users" in tables
        assert "sessions" in tables
        assert "audit_logs" in tables

        print("PASS: All three tables created")

        foreign_keys = conn.execute(
            "PRAGMA foreign_keys"
        ).fetchone()[0]

        assert foreign_keys == 1

        print("PASS: Foreign key enforcement enabled")

print("All database tests passed!")