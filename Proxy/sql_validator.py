from dataclasses import dataclass
from sqlglot import parse
from sqlglot import expressions as exp
from sqlglot.errors import ParseError


@dataclass
class ValidationResult:
    allowed: bool
    reason: str


class SQLValidator:
    def __init__(self):
        self.allowed_tables = {
            "film",
            "film_actor",
            "film_category",
            "actor",
            "category",
            "inventory",
            "rental",
            "payment"
        }

    def validate(self, sql: str) -> ValidationResult:

        if not sql or not sql.strip():
            return ValidationResult(
                False,
                "Query is empty."
            )

        try:
            statements = parse(sql, read="postgres")
        except ParseError:
            return ValidationResult(
                False,
                "Invalid SQL syntax."
            )

        if len(statements) != 1:
            return ValidationResult(
                False,
                "Multiple SQL statements are not allowed."
            )

        query = statements[0]

        if not isinstance(query, exp.Query):
            return ValidationResult(
                False,
                "Only SELECT queries are allowed."
            )

        referenced_tables = {
            table.name
            for table in query.find_all(exp.Table)
        }

        unauthorized_tables = referenced_tables - self.allowed_tables

        if unauthorized_tables:
            return ValidationResult(
                False,
                "Unauthorized table(s): "
                + ", ".join(sorted(unauthorized_tables))
            )

        return ValidationResult(
            True,
            "Query passed security validation."
        )
