
import os
import psycopg


class DatabaseExecutor:
    ROLE_DATABASE_ENV = {
        "user": "USER_REPLICA_DATABASE_URL",
        "manager": "FULL_REPLICA_DATABASE_URL",
        "admin": "FULL_REPLICA_DATABASE_URL",
    }

    def __init__(self, role: str):
        if role not in self.ROLE_DATABASE_ENV:
            raise ValueError("Invalid or unauthorized database role")

        environment_variable = self.ROLE_DATABASE_ENV[role]
        self.database_url = os.getenv(environment_variable)

        if not self.database_url:
            raise ValueError(
                f"Database connection is not configured for role: {role}"
            )

    def connect(self):
        return psycopg.connect(self.database_url)

    def execute_query(self, sql, max_rows=100):
        if not isinstance(max_rows, int) or isinstance(max_rows, bool) or not 1 <= max_rows <= 1000:
            raise ValueError("max_rows must be an integer between 1 and 1000")

        with self.connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute("SET TRANSACTION READ ONLY")
                cursor.execute("SET LOCAL statement_timeout = '5s'")

                cursor.execute(sql)

                # Retrieve the column names returned by PostgreSQL.
                columns = [column.name for column in cursor.description]

                rows = cursor.fetchmany(max_rows + 1)
                truncated = len(rows) > max_rows

                if truncated:
                    rows = rows[:max_rows]

                return {
                    "columns": columns,
                    "rows": rows,
                    "row_count": len(rows),
                    "truncated": truncated
                }
