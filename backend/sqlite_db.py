# SQLite database configuration, connection management, and initialization.
# Supports schema creation and migration of existing application databases.

import sqlite3
from pathlib import Path
from contextlib import closing


# Resolve the backend directory independently of the working directory.
BASE_DIR = Path(__file__).resolve().parent

# Define the default location of the application database.
DB_PATH = BASE_DIR / "data" / "application.db"


# Establish a configured SQLite database connection.
def get_connection(db_path=None) -> sqlite3.Connection:

    # Use the default database unless an alternative path is provided.
    # Alternative paths allow isolated databases to be used during testing.
    database = Path(db_path) if db_path is not None else DB_PATH

    # Create the database storage directory if it does not exist.
    database.parent.mkdir(parents=True, exist_ok=True)

    # Open a connection to the SQLite database.
    conn = sqlite3.connect(database)

    # Enable foreign key enforcement for this connection.
    # SQLite requires this setting to be enabled for each connection.
    # This ensures foreign key constraints and cascading operations are enforced.
    conn.execute("PRAGMA foreign_keys = ON")

    # Allow database records to be accessed by column name
    # and converted into dictionaries when needed.
    conn.row_factory = sqlite3.Row

    return conn


# Initialize the application database and apply required schema updates.
def initialize_database(db_path=None) -> None:

    # Locate and read the application database schema.
    schema_path = BASE_DIR / "schema.sql"
    schema = schema_path.read_text(encoding="utf-8")

    with closing(get_connection(db_path)) as conn:

        # Create missing tables and indexes using schema.sql.
        # Existing tables and their records are preserved.
        conn.executescript(schema)

        # ============================================================
        # DATABASE MIGRATIONS
        # ============================================================

        # CREATE TABLE IF NOT EXISTS does not modify existing tables.
        # Check for missing columns introduced during later development
        # and add them without requiring the database to be recreated.

        # Inspect the sessions table for CSRF token support.
        columns = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(sessions)")
        }

        # Add CSRF token storage to databases created before
        # CSRF protection was implemented.
        if "csrf_token_hash" not in columns:
            conn.execute("""
                ALTER TABLE sessions
                ADD COLUMN csrf_token_hash TEXT
            """)

        # Inspect the users table for mandatory password change support.
        columns = {
            row[1]
            for row in conn.execute("PRAGMA table_info(users)")
        }

        # Add mandatory password change support to existing databases.
        # Default to 0 so existing users are not automatically required
        # to change their passwords during the migration.
        if "must_change_password" not in columns:
            conn.execute("""
                ALTER TABLE users
                ADD COLUMN must_change_password INTEGER NOT NULL DEFAULT 0
                CHECK (must_change_password IN (0, 1))
            """)

        # Commit any outstanding database changes.
        conn.commit()


# Allow the database to be initialized directly from the command line.
if __name__ == "__main__":
    initialize_database()
    print("Database initialized successfully!")