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

        # Commit changes
        conn.commit()

if __name__ == "__main__":
    initialize_database()
    print("Database initialized successfully!")