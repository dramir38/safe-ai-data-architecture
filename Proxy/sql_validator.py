from dataclasses import dataclass, field
from sqlglot.optimizer.scope import Scope
from sqlglot import parse
from sqlglot import expressions as exp
from sqlglot.errors import ParseError
from sqlglot.optimizer.scope import traverse_scope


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

        self.schema_columns = {
            "actor": {
                "actor_id", "first_name", "last_name", "last_update"
            },
            "category": {
                "category_id", "name", "last_update"
            },
            "film": {
                "film_id", "title", "description", "release_year",
                "language_id", "original_language_id",
                "rental_duration", "rental_rate", "length",
                "replacement_cost", "rating", "last_update",
                "special_features", "fulltext", "length_hours"
            },
            "film_actor": {
                "actor_id", "film_id", "last_update"
            },
            "film_category": {
                "film_id", "category_id", "last_update"
            },
            "inventory": {
                "inventory_id", "film_id", "store_id", "last_update"
            },
            "payment": {
                "payment_id", "customer_id", "staff_id",
                "rental_id", "amount", "payment_date", "uuid"
            },
            "rental": {
                "rental_id", "rental_date", "inventory_id",
                "customer_id", "return_date"
            }
        }

        # Tables are derived from our policy rather than
        # maintaining a second separate list.
        self.allowed_tables = set(self.allowed_columns.keys())
        self.allowed_functions = {
            "count",
            "sum",
            "avg",
            "min",
            "max"
        }
        self.max_requested_limit = 1000 #CHANGE LATERRRRRR

    def _get_cte_info(self, query):

        cte_names = set()
        cte_output_columns = {}

        for cte in query.find_all(exp.CTE):

            cte_name = cte.alias
            cte_names.add(cte_name)

            output_columns = set()
            cte_query = cte.this

            for select in cte_query.find_all(exp.Select):

                for expression in select.expressions:

                    alias = expression.alias

                    if alias:
                        output_columns.add(alias)

                    elif isinstance(expression, exp.Column):
                        output_columns.add(expression.name)

            cte_output_columns[cte_name] = output_columns

        return cte_names, cte_output_columns

    def _get_subquery_info(self, query):

        subquery_aliases = set()
        subquery_output_columns = {}

        for subquery in query.find_all(exp.Subquery):

            alias = subquery.alias

            # A derived table should have an alias so that
            # its output columns can be referenced safely.
            if not alias:
                continue

            subquery_aliases.add(alias)

            output_columns = set()

            subquery_query = subquery.this

            for select in subquery_query.find_all(exp.Select):

                for expression in select.expressions:

                    expression_alias = expression.alias

                    if expression_alias:
                        output_columns.add(expression_alias)

                    elif isinstance(expression, exp.Column):
                        output_columns.add(expression.name)

            subquery_output_columns[alias] = output_columns

        return subquery_aliases, subquery_output_columns

    def _get_physical_tables(self, query, cte_names):

        all_table_references = {
            table.name
            for table in query.find_all(exp.Table)
        }

        return all_table_references - cte_names

    def _get_table_aliases(self, query, cte_names):

        table_aliases = {}

        for table in query.find_all(exp.Table):

            real_table_name = table.name
            alias_name = table.alias

            if real_table_name in cte_names:
                continue

            if alias_name:
                table_aliases[alias_name] = real_table_name

        return table_aliases

    def _validate_tables(self, referenced_tables):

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

        return None

    def _validate_wildcards(self, query, referenced_tables):

        for select in query.find_all(exp.Select):

            for expression in select.expressions:

                # SELECT *
                if isinstance(expression, exp.Star):
                    return ValidationResult(
                        False,
                        "Wildcard SELECT (*) is not allowed. "
                        "Columns must be explicitly requested.",
                        tables=sorted(referenced_tables)
                    )

                # SELECT film.*
                if (
                        isinstance(expression, exp.Column)
                        and isinstance(expression.this, exp.Star)
                ):
                    return ValidationResult(
                        False,
                        "Qualified wildcard selections are not allowed.",
                        tables=sorted(referenced_tables)
                    )

        return None

    def _validate_physical_columns_by_scope(self, query):

        for select in query.find_all(exp.Select):

            # Collect physical tables used directly by this SELECT.
            local_tables = {}

            from_clause = select.args.get("from_")

            sources = []

            if from_clause:
                sources.append(from_clause.this)

            for join in select.args.get("joins") or []:
                sources.append(join.this)

            for source in sources:

                if not isinstance(source, exp.Table):
                    continue

                table_name = source.name

                # CTE references are handled separately.
                if table_name not in self.allowed_tables:
                    continue

                alias = source.alias or table_name
                local_tables[alias] = table_name

            # Validate columns belonging directly to this SELECT.
            for column in select.find_all(exp.Column):

                if column.find_ancestor(exp.Select) is not select:
                    continue

                column_name = column.name
                table_reference = column.table

                if table_reference:
                    table_name = local_tables.get(table_reference)

                    # Other references require separate scope resolution.
                    if table_name is None:
                        continue

                elif len(local_tables) == 1:
                    table_name = next(iter(local_tables.values()))

                else:
                    # Multiple sources require more detailed resolution.
                    continue

                if column_name not in self.allowed_columns[table_name]:
                    return ValidationResult(
                        False,
                        f"Column '{column_name}' is not allowed "
                        f"on table '{table_name}'.",
                        tables=[table_name]
                    )

        return None

    def _validate_columns(
            self,
            query,
            referenced_tables,
            table_aliases,
            cte_output_columns,
            subquery_output_columns
    ):

        referenced_columns = list(
            query.find_all(exp.Column)
        )

        # ------------------------------------------
        # Require qualification with multiple tables
        # ------------------------------------------

        if len(referenced_tables) > 1:

            for column in referenced_columns:

                if not column.table:
                    return ValidationResult(
                        False,
                        f"Column '{column.name}' must include its table "
                        f"name when multiple tables are used.",
                        tables=sorted(referenced_tables)
                    )

        # ------------------------------------------
        # Validate qualified columns
        # ------------------------------------------

        for column in referenced_columns:

            column_name = column.name
            table_reference = column.table

            if table_reference:

                # ------------------------------------------
                # Derived-table / subquery column
                # ------------------------------------------

                if table_reference in subquery_output_columns:

                    if column_name not in subquery_output_columns[table_reference]:
                        return ValidationResult(
                            False,
                            f"Column '{column_name}' is not exposed "
                            f"by subquery '{table_reference}'.",
                            tables=sorted(referenced_tables)
                        )

                    continue

                # ------------------------------------------
                # Physical table / physical table alias
                # ------------------------------------------

                real_table_name = table_aliases.get(
                    table_reference,
                    table_reference
                )

                if real_table_name not in self.allowed_tables:
                    return ValidationResult(
                        False,
                        f"Unauthorized table or alias: {table_reference}",
                        tables=sorted(referenced_tables)
                    )

                if column_name not in self.allowed_columns[real_table_name]:
                    return ValidationResult(
                        False,
                        f"Column '{column_name}' is not allowed "
                        f"on table '{real_table_name}'.",
                        tables=sorted(referenced_tables)
                    )

        # ------------------------------------------
        # Collect CTE-created columns
        # ------------------------------------------

        all_cte_columns = set()

        for columns in cte_output_columns.values():
            all_cte_columns.update(columns)

        # ------------------------------------------
        # Validate unqualified columns
        # ------------------------------------------

        if len(referenced_tables) == 1:

            table_name = next(iter(referenced_tables))

            for column in referenced_columns:

                if column.table:
                    continue

                column_name = column.name

                if column_name in all_cte_columns:
                    continue

                if column_name not in self.allowed_columns[table_name]:
                    return ValidationResult(
                        False,
                        f"Column '{column_name}' is not allowed "
                        f"on table '{table_name}'.",
                        tables=sorted(referenced_tables)
                    )

        return None

    def _validate_functions(self, query, referenced_tables):

        for function in query.find_all(exp.Func):

            # EXISTS is a SQL predicate, not a user-callable
            # function. Its subquery is validated separately
            # by the other security checks.
            if isinstance(function, exp.Exists):
                continue

            if isinstance(function, exp.Anonymous):
                function_name = function.name.lower()
            else:
                function_name = function.sql_name().lower()

            if function_name not in self.allowed_functions:
                return ValidationResult(
                    False,
                    f"Function '{function_name.upper()}' is not allowed.",
                    tables=sorted(referenced_tables)
                )

        return None

    def _validate_limit(self, query, referenced_tables):

        limit = query.args.get("limit")

        # No explicit LIMIT is okay.
        # The execution layer will enforce the hard result cap later.
        if limit is None:
            return None

        limit_expression = limit.expression

        # Fail closed if the LIMIT is not a simple numeric literal.
        if not isinstance(limit_expression, exp.Literal):
            return ValidationResult(
                False,
                "LIMIT must be a numeric literal.",
                tables=sorted(referenced_tables)
            )

        try:
            limit_value = int(limit_expression.this)

        except (TypeError, ValueError):
            return ValidationResult(
                False,
                "LIMIT must be a valid integer.",
                tables=sorted(referenced_tables)
            )

        if limit_value <= 0:
            return ValidationResult(
                False,
                "LIMIT must be greater than zero.",
                tables=sorted(referenced_tables)
            )

        if limit_value > self.max_requested_limit:
            return ValidationResult(
                False,
                f"LIMIT {limit_value} exceeds the maximum allowed "
                f"limit of {self.max_requested_limit}.",
                tables=sorted(referenced_tables)
            )

        return None

    def _validate_columns_by_scope(self, query):

        scopes = traverse_scope(query)

        if scopes is None:
            return ValidationResult(
                False,
                "Unable to analyze SQL query scopes."
            )

        for scope in scopes:

            for column in scope.columns:

                column_name = column.name
                table_reference = column.table

                if table_reference in scope.sources:

                    source = scope.sources[table_reference]

                    if isinstance(source, Scope):
                        output_columns = self._get_source_output_columns(source)

                        if column_name not in output_columns:
                            return ValidationResult(
                                False,
                                f"Column '{column_name}' is not exposed "
                                f"by source '{table_reference}'."
                            )

                        continue

                    if isinstance(source, exp.Table):
                        table_name = source.name

                    else:
                        return ValidationResult(
                            False,
                            f"Unsupported source type for '{table_reference}'."
                        )

                elif not table_reference:
                    result = self._resolve_unqualified_column(scope, column_name)

                    if result is not None:
                        return result

                    continue

                else:
                    if table_reference:
                        # Check whether the alias belongs to an outer query scope.
                        parent_scope = scope.parent
                        found_in_parent = False

                        while parent_scope is not None:
                            if table_reference in parent_scope.sources:
                                found_in_parent = True
                                break

                            parent_scope = parent_scope.parent

                        if found_in_parent:
                            source = parent_scope.sources[table_reference]

                            if isinstance(source, Scope):
                                if column_name not in self._get_source_output_columns(source):
                                    return ValidationResult(
                                        False,
                                        f"Column '{column_name}' is not exposed "
                                        f"by outer source '{table_reference}'."
                                    )

                            elif isinstance(source, exp.Table):
                                table_name = source.name

                                if table_name not in self.allowed_tables:
                                    return ValidationResult(
                                        False,
                                        f"Table '{table_name}' is not allowed."
                                    )

                                if column_name not in self.allowed_columns[table_name]:
                                    return ValidationResult(
                                        False,
                                        f"Column '{column_name}' is not allowed "
                                        f"on table '{table_name}'."
                                    )

                            else:
                                return ValidationResult(
                                    False,
                                    "Unsupported outer query source."
                                )

                            continue

                        return ValidationResult(
                            False,
                            f"Undefined table alias '{table_reference}'."
                        )

                if table_name not in self.allowed_tables:
                    return ValidationResult(
                        False,
                        f"Table '{table_name}' is not allowed."
                    )

                if column_name not in self.allowed_columns[table_name]:
                    return ValidationResult(
                        False,
                        f"Column '{column_name}' is not allowed "
                        f"on table '{table_name}'.",
                        tables=[table_name]
                    )

        return None

    def _get_source_output_columns(self, source: Scope) -> set[str]:
        """
        Return the column names exposed by a CTE or derived table.
        Explicit CTE column lists override SELECT output names.
        """
        query_expression = source.expression

        # Set operations expose column names from their left query.
        while isinstance(query_expression, exp.SetOperation):
            query_expression = query_expression.left

        output_columns = {
            expression.alias_or_name
            for expression in query_expression.expressions
        }

        cte = source.expression.parent

        if isinstance(cte, exp.CTE):
            cte_alias = cte.args.get("alias")

            if cte_alias is not None:
                declared_columns = cte_alias.args.get("columns") or []

                if declared_columns:
                    output_columns = {
                        column.name
                        for column in declared_columns
                    }

        return output_columns

    def _validate_set_operations(self, query):
        for operation in query.find_all(exp.SetOperation):
            left = operation.left
            right = operation.right

            # Follow nested set operations to their SELECT branches.
            while isinstance(left, exp.SetOperation):
                left = left.left

            while isinstance(right, exp.SetOperation):
                right = right.left

            if not isinstance(left, exp.Select) or not isinstance(right, exp.Select):
                return ValidationResult(
                    False,
                    "Unsupported set operation structure."
                )

            if len(left.expressions) != len(right.expressions):
                return ValidationResult(
                    False,
                    "Set operation branches must return "
                    "the same number of columns."
                )

        return None

    def _source_exposes_column(self, source, column_name):
        if isinstance(source, Scope):
            return column_name in self._get_source_output_columns(source)

        if isinstance(source, exp.Table):
            table_name = source.name
            return column_name in self.allowed_columns.get(table_name, set())

        return False

    def _source_contains_column(self, source, column_name):
        if isinstance(source, Scope):
            return column_name in self._get_source_output_columns(source)

        if isinstance(source, exp.Table):
            table_name = source.name
            return column_name in self.schema_columns.get(table_name, set())

        return False

    def _resolve_unqualified_column(self, scope, column_name):
        current_scope = scope

        while current_scope is not None:
            matching_sources = []

            for source in current_scope.sources.values():
                if self._source_contains_column(source, column_name):
                    matching_sources.append(source)

            if len(matching_sources) > 1:
                return ValidationResult(
                    False,
                    f"Ambiguous column '{column_name}'."
                )

            if len(matching_sources) == 1:
                source = matching_sources[0]

                if self._source_exposes_column(source, column_name):
                    return None

                return ValidationResult(
                    False,
                    f"Column '{column_name}' is not allowed."
                )

            current_scope = current_scope.parent

        return ValidationResult(
            False,
            f"Column '{column_name}' could not be resolved."
        )

    def validate(self, sql: str) -> ValidationResult:

        # ------------------------------------------
        # 1. Empty input
        # ------------------------------------------

        if not sql or not sql.strip():
            return ValidationResult(
                False,
                "Query is empty."
            )

        # ------------------------------------------
        # 2. Parse SQL
        # ------------------------------------------

        try:
            statements = parse(sql, read="postgres")

        except ParseError:
            return ValidationResult(
                False,
                "Invalid SQL syntax."
            )

        # ------------------------------------------
        # 3. Single statement only
        # ------------------------------------------

        if len(statements) != 1:
            return ValidationResult(
                False,
                "Multiple SQL statements are not allowed."
            )

        query = statements[0]

        # ------------------------------------------
        # 4. Query operations only
        # ------------------------------------------

        if not isinstance(query, exp.Query):
            return ValidationResult(
                False,
                "Only SELECT queries are allowed."
            )

        # Reject data-modifying operations nested inside queries.
        forbidden_operations = (
            exp.Insert,
            exp.Update,
            exp.Delete,
            exp.Create,
            exp.Drop,
            exp.Alter,
            exp.Merge,
            exp.Command
        )

        for operation in query.walk():
            if isinstance(operation, forbidden_operations):
                return ValidationResult(
                    False,
                    "Data-modifying or administrative SQL "
                    "operations are not allowed."
                )

        # Reject row-locking clauses such as FOR UPDATE
        # and FOR SHARE, including nested queries.
        for operation in query.walk():
            if isinstance(operation, exp.Lock):
                return ValidationResult(
                    False,
                    "SQL locking clauses are not allowed."
                )

        # ------------------------------------------
        # 5. Discover query structure
        # ------------------------------------------

        cte_names, cte_output_columns = (
            self._get_cte_info(query)
        )

        subquery_aliases, subquery_output_columns = (
            self._get_subquery_info(query)
        )

        referenced_tables = self._get_physical_tables(
            query,
            cte_names
        )

        table_aliases = self._get_table_aliases(
            query,
            cte_names
        )

        # ------------------------------------------
        # 6. Table security
        # ------------------------------------------

        result = self._validate_tables(
            referenced_tables
        )

        if result:
            return result

        # ------------------------------------------
        # 7. Wildcard security
        # ------------------------------------------

        result = self._validate_wildcards(
            query,
            referenced_tables
        )

        if result:
            return result

        # ------------------------------------------
        # 8. Column security
        # ------------------------------------------

        # Check physical table columns within each SELECT scope.
        result = self._validate_physical_columns_by_scope(query)

        if result:
            return result

        # Existing column validation.
        result = self._validate_columns(
            query,
            referenced_tables,
            table_aliases,
            cte_output_columns,
            subquery_output_columns
        )

        if result:
            return result

        # ------------------------------------------
        # 9. Function security
        # ------------------------------------------

        result = self._validate_functions(
            query,
            referenced_tables
        )

        if result:
            return result

        # ------------------------------------------
        # 10. LIMIT security
        # ------------------------------------------

        result = self._validate_limit(
            query,
            referenced_tables
        )

        if result:
            return result

        # ------------------------------------------
        # 11. Success
        # ------------------------------------------

        referenced_columns = {
            column.name
            for column in query.find_all(exp.Column)
        }

        return ValidationResult(
            True,
            "Query passed security validation.",
            tables=sorted(referenced_tables),
            columns=sorted(referenced_columns)
        )
