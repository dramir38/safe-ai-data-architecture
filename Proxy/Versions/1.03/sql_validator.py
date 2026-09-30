from dataclasses import dataclass, field

from sqlglot import parse
from sqlglot import expressions as exp
from sqlglot.errors import ParseError


@dataclass
class ValidationResult:
    allowed: bool
    reason: str

    # Useful later for audit logging
    tables: list[str] = field(default_factory=list)
    columns: list[str] = field(default_factory=list)


class SQLValidator:

    def __init__(self):

        # --------------------------------------------------
        # SECURITY POLICY
        # --------------------------------------------------
        # These are temporary Pagila-based policies.
        # Later these can be moved into a config file.

        self.allowed_columns = {

            "film": {
                "film_id",
                "title",
                "description",
                "release_year",
                "rental_duration",
                "rental_rate",
                "length",
                "replacement_cost",
                "rating"
            },

            "actor": {
                "actor_id",
                "first_name",
                "last_name"
            },

            "category": {
                "category_id",
                "name"
            },

            "film_actor": {
                "actor_id",
                "film_id"
            },

            "film_category": {
                "film_id",
                "category_id"
            },

            "inventory": {
                "inventory_id",
                "film_id",
                "store_id"
            },

            "rental": {
                "rental_id",
                "rental_date",
                "inventory_id",
                "customer_id",
                "return_date"
            },

            "payment": {
                "payment_id",
                "customer_id",
                "rental_id",
                "amount",
                "payment_date"
            }
        }

        # Tables are derived from our policy rather than
        # maintaining a second separate list.
        self.allowed_tables = set(self.allowed_columns.keys())

    def validate(self, sql: str) -> ValidationResult:

        # --------------------------------------------------
        # 1. EMPTY INPUT
        # --------------------------------------------------

        if not sql or not sql.strip():
            return ValidationResult(
                False,
                "Query is empty."
            )

        # --------------------------------------------------
        # 2. PARSE SQL
        # --------------------------------------------------

        try:
            statements = parse(sql, read="postgres")

        except ParseError:
            return ValidationResult(
                False,
                "Invalid SQL syntax."
            )

        # --------------------------------------------------
        # 3. SINGLE STATEMENT ONLY
        # --------------------------------------------------

        if len(statements) != 1:
            return ValidationResult(
                False,
                "Multiple SQL statements are not allowed."
            )

        query = statements[0]

        # --------------------------------------------------
        # 4. QUERY OPERATIONS ONLY
        # --------------------------------------------------

        if not isinstance(query, exp.Query):
            return ValidationResult(
                False,
                "Only SELECT queries are allowed."
            )

        # --------------------------------------------------
        # 5. FIND REFERENCED TABLES
        # --------------------------------------------------

        referenced_tables = {
            table.name
            for table in query.find_all(exp.Table)
        }

        # --------------------------------------------------
        # 6. TABLE ALLOWLIST
        # --------------------------------------------------

        unauthorized_tables = (
                referenced_tables - self.allowed_tables
        )

        if unauthorized_tables:
            return ValidationResult(
                False,
                "Unauthorized table(s): "
                + ", ".join(sorted(unauthorized_tables)),
                tables=sorted(referenced_tables)
            )

        # --------------------------------------------------
        # 7. BLOCK SELECT * BUT ALLOW COUNT(*)
        # --------------------------------------------------

        for select in query.find_all(exp.Select):

            for expression in select.expressions:

                # Direct SELECT *
                if isinstance(expression, exp.Star):
                    return ValidationResult(
                        False,
                        "Wildcard SELECT (*) is not allowed. "
                        "Columns must be explicitly requested.",
                        tables=sorted(referenced_tables)
                    )

                # Qualified wildcard: SELECT film.*
                if isinstance(expression, exp.Column) and isinstance(
                        expression.this, exp.Star
                ):
                    return ValidationResult(
                        False,
                        "Qualified wildcard selections are not allowed.",
                        tables=sorted(referenced_tables)
                    )

        # --------------------------------------------------
        # 8. EXTRACT REFERENCED COLUMNS
        # --------------------------------------------------

        referenced_columns = list(
            query.find_all(exp.Column)
        )
        # --------------------------------------------------
        # REQUIRE QUALIFIED COLUMNS FOR MULTI-TABLE QUERIES
        # --------------------------------------------------

        if len(referenced_tables) > 1:

            for column in referenced_columns:

                if not column.table:
                    return ValidationResult(
                        False,
                        f"Column '{column.name}' must include its table "
                        f"name when multiple tables are used.",
                        tables=sorted(referenced_tables)
                    )

        # --------------------------------------------------
        # 9. VALIDATE QUALIFIED COLUMNS
        # --------------------------------------------------
        #
        # Example:
        #
        #   SELECT film.title
        #   FROM film
        #
        # SQLGlot gives us:
        #
        #   column.name  -> title
        #   column.table -> film

        for column in referenced_columns:

            column_name = column.name
            table_name = column.table

            # If the SQL explicitly identifies the table,
            # we can enforce the exact table/column policy.
            if table_name:

                if table_name not in self.allowed_tables:
                    return ValidationResult(
                        False,
                        f"Unauthorized table: {table_name}",
                        tables=sorted(referenced_tables)
                    )

                if column_name not in self.allowed_columns[table_name]:
                    return ValidationResult(
                        False,
                        f"Column '{column_name}' is not allowed "
                        f"on table '{table_name}'.",
                        tables=sorted(referenced_tables)
                    )

        # --------------------------------------------------
        # 10. VALIDATE UNQUALIFIED COLUMNS
        # --------------------------------------------------
        #
        # Example:
        #
        #   SELECT title
        #   FROM film
        #
        # Here SQLGlot knows "title", but the SQL itself
        # didn't explicitly say "film.title".
        #
        # If only ONE table is involved, we can safely
        # determine which table the column belongs to.

        if len(referenced_tables) == 1:

            table_name = next(iter(referenced_tables))

            for column in referenced_columns:

                if column.table:
                    continue

                column_name = column.name

                if column_name not in self.allowed_columns[table_name]:
                    return ValidationResult(
                        False,
                        f"Column '{column_name}' is not allowed "
                        f"on table '{table_name}'.",
                        tables=sorted(referenced_tables)
                    )

        # --------------------------------------------------
        # 11. SUCCESS
        # --------------------------------------------------

        column_names = sorted({
            column.name
            for column in referenced_columns
        })

        return ValidationResult(
            True,
            "Query passed security validation.",
            tables=sorted(referenced_tables),
            columns=column_names
        )
