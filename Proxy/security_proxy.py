from Proxy.sql_validator import SQLValidator
from Proxy.database import DatabaseExecutor


class SecurityProxy:

    def __init__(self):
        self.validator = SQLValidator()
        self.executor = DatabaseExecutor()

    def execute(self, sql: str):
        validation = self.validator.validate(sql)

        if not validation.allowed:
            return {
                "allowed": False,
                "reason": validation.reason,
                "rows": []
            }

        result = self.executor.execute_query(sql)

        return {
            "allowed": True,
            "reason": validation.reason,
            **result
        }
