import sqlite3
from pathlib import Path
from contextlib import closing

# Locate the backend directory
BASE_DIR = Path(__file__).resolve().parent

# Define where the database will be stored
DB_PATH = BASE_DIR / "data" / "application.db"


def get_connection(db_path=None) -> sqlite3.Connection:

    # Use the default database unless another path is provided
    database = Path(db_path) if db_path is not None else DB_PATH

    # Create the database directory if necessary
    database.parent.mkdir(parents=True, exist_ok=True)

    # Establish SQLite connection
    conn = sqlite3.connect(database)

    # Enable foreign key enforcement
    conn.execute("PRAGMA foreign_keys = ON")

    # Allow database records to be accessed by column name
    conn.row_factory = sqlite3.Row

    return conn

def initialize_database(db_path=None) -> None:

    # Locate schema.sql
    schema_path = BASE_DIR / "schema.sql"

    # Read SQL statements
    schema = schema_path.read_text(encoding="utf-8")

    # Connect to SQLite
    with closing(get_connection(db_path)) as conn:

        # Execute all SQL statements in schema.sql
        conn.executescript(schema)

        # Check whether the sessions table supports CSRF tokens
        columns = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(sessions)")
        }

        # Add CSRF token storage to existing databases
        if "csrf_token_hash" not in columns:
            conn.execute("""
                ALTER TABLE sessions
                ADD COLUMN csrf_token_hash TEXT
            """)

        # Check the existing users table for the new column
        columns = {
            row[1]
            for row in conn.execute("PRAGMA table_info(users)")
        }

        # Add the column if it doesn't already exist
        if "must_change_password" not in columns:
            conn.execute("""
                ALTER TABLE users
                ADD COLUMN must_change_password INTEGER NOT NULL DEFAULT 0
                CHECK (must_change_password IN (0, 1))
            """)

        # Add persistent login lockout fields to existing databases.
        user_columns = {
            row["name"] for row in conn.execute("PRAGMA table_info(users)")
        }
        if "failed_login_attempts" not in user_columns:
            conn.execute("""
                ALTER TABLE users
                ADD COLUMN failed_login_attempts INTEGER NOT NULL DEFAULT 0
                CHECK (failed_login_attempts >= 0)
            """)
        if "locked_until" not in user_columns:
            conn.execute("ALTER TABLE users ADD COLUMN locked_until TEXT")

        # Commit changes
        conn.commit()

if __name__ == "__main__":
    initialize_database()
    print("Database initialized successfully!")