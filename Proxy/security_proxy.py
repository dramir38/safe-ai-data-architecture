from Proxy.sql_validator import SQLValidator
from Proxy.database import DatabaseExecutor


class SecurityProxy:
    ALLOWED_ROLES = {"user", "manager", "admin"}

    def __init__(self):
        self.validator = SQLValidator()

    def execute(self, sql: str, role: str):
        # Reject missing or unauthorized roles.
        if role not in self.ALLOWED_ROLES:
            return {
                "allowed": False,
                "reason": "Invalid or unauthorized role",
                "columns": [],
                "rows": []
            }

        # Validate SQL before connecting to a database.
        validation = self.validator.validate(sql)

        if not validation.allowed:
            return {
                "allowed": False,
                "reason": validation.reason,
                "columns": [],
                "rows": []
            }

        # Route the query to the correct database.
        executor = DatabaseExecutor(role=role)
        result = executor.execute_query(sql)

        return {
            "allowed": True,
            "reason": validation.reason,
            **result
        }
