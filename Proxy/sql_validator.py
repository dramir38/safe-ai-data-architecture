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
            # Adding the following table allowed masking demonstration in frontend.
            #"customer": {"customer_id","first_name","last_name","email",},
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
            # Adding the following table allowed masking demonstration in frontend.
            #"customer": {"customer_id", "first_name", "last_name", "email"},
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
        self.allowed_cast_types = {
            "TEXT",
            "VARCHAR",
            "CHAR",
            "INT",
            "BIGINT",
            "SMALLINT",
            "DECIMAL",
            "NUMERIC",
            "FLOAT",
            "DOUBLE",
            "BOOLEAN",
            "DATE",
            "TIMESTAMP",
            "TIMESTAMPTZ"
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

            # Reject schema-qualified function calls.
            # SQLGlot represents public.count(...) as a Dot
            # containing a function expression.
            if isinstance(function.parent, exp.Dot):
                return ValidationResult(
                    False,
                    "Schema-qualified function calls are not allowed.",
                    tables=sorted(referenced_tables)
                )

            # EXISTS is a SQL predicate, not a user-callable
            # function. Its subquery is validated separately
            # by the other security checks.
            if isinstance(function, exp.Exists):
                continue
            # Allow PostgreSQL type casts.
            # Referenced columns are checked separately by the column validator.
            if isinstance(function, exp.Cast):

                target_type = function.args.get("to")

                if not isinstance(target_type, exp.DataType):
                    return ValidationResult(
                        False,
                        "Unsupported cast target type.",
                        tables=sorted(referenced_tables)
                    )

                type_name = str(target_type.this).upper()

                if isinstance(target_type.this, exp.DataType.Type):
                    type_name = target_type.this.name.upper()

                if type_name not in self.allowed_cast_types:
                    return ValidationResult(
                        False,
                        f"Cast to type '{type_name}' is not allowed.",
                        tables=sorted(referenced_tables)
                    )
                # Restrict explicit VARCHAR cast lengths.
                if type_name in {"VARCHAR", "CHAR"}:

                    parameters = target_type.args.get("expressions") or []

                    if parameters:

                        # Only permit one numeric length parameter.
                        if len(parameters) != 1:
                            return ValidationResult(
                                False,
                                "VARCHAR must have exactly one length parameter.",
                                tables=sorted(referenced_tables)
                            )

                        parameter = parameters[0]

                        # SQLGlot wraps type parameters in DataTypeParam.
                        if not isinstance(parameter, exp.DataTypeParam):
                            return ValidationResult(
                                False,
                                "Unsupported VARCHAR length parameter.",
                                tables=sorted(referenced_tables)
                            )

                        length_expression = parameter.this

                        if (
                                not isinstance(length_expression, exp.Literal)
                                or length_expression.is_string
                        ):
                            return ValidationResult(
                                False,
                                "VARCHAR length must be an integer literal.",
                                tables=sorted(referenced_tables)
                            )

                        try:
                            length = int(length_expression.this)
                        except (TypeError, ValueError):
                            return ValidationResult(
                                False,
                                "Invalid VARCHAR length.",
                                tables=sorted(referenced_tables)
                            )

                        if not 1 <= length <= 255:
                            return ValidationResult(
                                False,
                                "VARCHAR cast length must be between 1 and 255.",
                                tables=sorted(referenced_tables)
                            )
                # Restrict NUMERIC and DECIMAL precision and scale.
                if type_name in {"NUMERIC", "DECIMAL"}:

                    parameters = target_type.args.get("expressions") or []

                    if parameters:

                        if len(parameters) not in (1, 2):
                            return ValidationResult(
                                False,
                                "NUMERIC requires one or two parameters.",
                                tables=sorted(referenced_tables)
                            )

                        values = []

                        for parameter in parameters:

                            if not isinstance(parameter, exp.DataTypeParam):
                                return ValidationResult(
                                    False,
                                    "Unsupported NUMERIC parameter.",
                                    tables=sorted(referenced_tables)
                                )

                            literal = parameter.this

                            if (
                                    not isinstance(literal, exp.Literal)
                                    or literal.is_string
                                    or not literal.this.isdigit()
                            ):
                                return ValidationResult(
                                    False,
                                    "NUMERIC parameters must be integer literals.",
                                    tables=sorted(referenced_tables)
                                )

                            values.append(int(literal.this))

                        precision = values[0]
                        scale = values[1] if len(values) == 2 else 0

                        if not 1 <= precision <= 38:
                            return ValidationResult(
                                False,
                                "NUMERIC precision must be between 1 and 38.",
                                tables=sorted(referenced_tables)
                            )

                        if not 0 <= scale <= precision:
                            return ValidationResult(
                                False,
                                "NUMERIC scale must be between 0 and precision.",
                                tables=sorted(referenced_tables)
                            )
                # Reject unexpected parameters on all other allowed cast types.
                if type_name not in {"VARCHAR", "CHAR", "NUMERIC", "DECIMAL"}:

                    parameters = target_type.args.get("expressions") or []

                    if parameters:
                        return ValidationResult(
                            False,
                            f"Cast to type '{type_name}' does not allow parameters.",
                            tables=sorted(referenced_tables)
                        )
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

        # Check LIMIT clauses in every query scope,
        # including CTEs and derived tables.
        for operation in query.walk():

            if not isinstance(operation, (exp.Select, exp.SetOperation)):
                continue

            limit = operation.args.get("limit")

            if limit is None:
                continue

            limit_expression = limit.expression

            # Require a simple integer literal.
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

    def _validate_offset(self, query, referenced_tables):

        max_offset = 1000

        for operation in query.walk():

            if not isinstance(operation, (exp.Select, exp.SetOperation)):
                continue

            offset = operation.args.get("offset")

            if offset is None:
                continue

            offset_expression = offset.expression

            # Require a simple integer literal.
            if not isinstance(offset_expression, exp.Literal):
                return ValidationResult(
                    False,
                    "OFFSET must be a numeric literal.",
                    tables=sorted(referenced_tables)
                )

            try:
                offset_value = int(offset_expression.this)

            except (TypeError, ValueError):
                return ValidationResult(
                    False,
                    "OFFSET must be a valid integer.",
                    tables=sorted(referenced_tables)
                )

            if offset_value < 0:
                return ValidationResult(
                    False,
                    "OFFSET cannot be negative.",
                    tables=sorted(referenced_tables)
                )

            if offset_value > max_offset:
                return ValidationResult(
                    False,
                    f"OFFSET {offset_value} exceeds the maximum allowed "
                    f"offset of {max_offset}.",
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
            columns_to_check = list(scope.columns)

            # SQLGlot may omit HAVING columns from scope.columns.
            having = scope.expression.args.get("having")

            if having is not None:
                for column in having.find_all(exp.Column):

                    # Skip columns belonging to nested queries.
                    # Those columns are validated in their own scopes.
                    nearest_query = column.find_ancestor(exp.Query)

                    if nearest_query is not scope.expression:
                        continue

                    if column not in columns_to_check:
                        columns_to_check.append(column)

            for column in columns_to_check:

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

        parent = source.expression.parent

        # Explicit column aliases override SELECT output names
        # for both CTEs and derived tables.
        if isinstance(parent, (exp.CTE, exp.Subquery)):
            source_alias = parent.args.get("alias")

            if source_alias is not None:
                declared_columns = source_alias.args.get("columns") or []

                if declared_columns:
                    output_columns = {
                        column.name
                        for column in declared_columns
                    }

        return output_columns

    def _validate_duplicate_output_columns(self, query):
        for scope in traverse_scope(query):
            expression = scope.expression

            # Set operations expose the left query's column names.
            while isinstance(expression, exp.SetOperation):
                expression = expression.left

            if not isinstance(expression, exp.Select):
                continue

            # Only check CTEs and derived tables.
            parent = scope.expression.parent

            if not isinstance(parent, (exp.CTE, exp.Subquery)):
                continue

            output_names = [
                item.alias_or_name
                for item in expression.expressions
            ]

            # Explicit column lists override SELECT output names
            # for both CTEs and derived tables.
            if isinstance(parent, (exp.CTE, exp.Subquery)):
                source_alias = parent.args.get("alias")

                if source_alias is not None:
                    declared = source_alias.args.get("columns") or []

                    if declared:
                        output_names = [col.name for col in declared]

            # Reject duplicate exposed names.
            if len(output_names) != len(set(output_names)):
                return ValidationResult(
                    False,
                    "CTE or derived table exposes duplicate column names."
                )

        return None

    def _validate_cte_column_counts(self, query):
        for cte in query.find_all(exp.CTE):

            alias = cte.args.get("alias")
            declared_columns = alias.args.get("columns") or []

            if not declared_columns:
                continue

            cte_query = cte.this

            while isinstance(cte_query, exp.SetOperation):
                cte_query = cte_query.left

            if not isinstance(cte_query, exp.Select):
                return ValidationResult(
                    False,
                    "Unsupported CTE query structure."
                )

            actual_count = len(cte_query.expressions)
            declared_count = len(declared_columns)

            if declared_count != actual_count:
                return ValidationResult(
                    False,
                    f"CTE '{alias.this.name}' declares {declared_count} "
                    f"columns but returns {actual_count}."
                )

        return None

    def _validate_table_schemas(self, query):

        for table in query.find_all(exp.Table):

            schema = table.db
            catalog = table.catalog

            if catalog:
                return ValidationResult(
                    False,
                    f"Database-qualified references are not allowed: '{table.sql()}'."
                )

            if schema and schema != "public":
                return ValidationResult(
                    False,
                    f"Schema '{schema}' is not allowed."
                )

        return None

    def _validate_recursive_ctes(self, query):

        for with_clause in query.find_all(exp.With):
            if with_clause.args.get("recursive"):
                return ValidationResult(
                    False,
                    "Recursive CTEs are not allowed."
                )

        return None

    def _validate_lateral(self, query):

        if query.find(exp.Lateral):
            return ValidationResult(
                False,
                "LATERAL queries are not allowed."
            )

        return None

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

    def _validate_join_using(self, query):
        for scope in traverse_scope(query):
            from_clause = scope.expression.args.get("from_")

            if from_clause is None:
                continue

            left_alias = from_clause.this.alias_or_name
            joined_aliases = [left_alias]

            for join in scope.expression.args.get("joins") or []:
                right_alias = join.this.alias_or_name
                using_columns = join.args.get("using") or []

                for column in using_columns:
                    column_name = column.name

                    # Validate the right-hand source.
                    right_source = scope.sources.get(right_alias)

                    if right_source is None:
                        return ValidationResult(
                            False,
                            f"Could not resolve JOIN source '{right_alias}'."
                        )

                    if not self._source_exposes_column(right_source, column_name):
                        return ValidationResult(
                            False,
                            f"Column '{column_name}' is not allowed "
                            f"in JOIN USING for source '{right_alias}'."
                        )

                    # Find the preceding sources that contain this column.
                    left_matches = []

                    for alias in joined_aliases:
                        source = scope.sources.get(alias)

                        if source is None:
                            return ValidationResult(
                                False,
                                f"Could not resolve JOIN source '{alias}'."
                            )

                        if self._source_contains_column(source, column_name):
                            left_matches.append((alias, source))

                    # The preceding join result must contain the column.
                    if not left_matches:
                        return ValidationResult(
                            False,
                            f"Column '{column_name}' was not found "
                            "in the preceding JOIN sources."
                        )

                    # Every matching source must be authorized.
                    for alias, source in left_matches:
                        if not self._source_exposes_column(source, column_name):
                            return ValidationResult(
                                False,
                                f"Column '{column_name}' is not allowed "
                                f"in JOIN USING for source '{alias}'."
                            )

                joined_aliases.append(right_alias)

        return None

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

        # Reject SELECT INTO statements, including nested queries.
        # PostgreSQL SELECT INTO can create a new table.
        for select in query.find_all(exp.Select):

            if select.args.get("into") is not None:
                return ValidationResult(
                    False,
                    "SELECT INTO statements are not allowed."
                )
        # ------------------------------------------
        # 5. Discover query structure
        # ------------------------------------------

        # ------------------------------------------
        # Reject recursive CTEs
        # ------------------------------------------

        result = self._validate_recursive_ctes(query)

        if result is not None:
            return result

        # Reject LATERAL queries
        result = self._validate_lateral(query)

        if result is not None:
            return result

        # Reject unauthorized schemas and database-qualified references
        result = self._validate_table_schemas(query)

        if result is not None:
            return result

        # JOIN USING CHECK
        result = self._validate_join_using(query)
        if result is not None:
            return result

        # Validate UNION, INTERSECT, and EXCEPT column counts
        result = self._validate_set_operations(query)

        if result is not None:
            return result

        # Validate explicitly declared CTE column counts
        result = self._validate_cte_column_counts(query)

        if result is not None:
            return result

        # Reject duplicate CTE and derived-table output names.
        result = self._validate_duplicate_output_columns(query)

        if result is not None:
            return result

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

        # New scope-aware column validation
        result = self._validate_columns_by_scope(query)

        if result is not None:
            return result

        # Check physical table columns within each SELECT scope.
        # result = self._validate_physical_columns_by_scope(query)
        #
        # if result:
        #     return result
        #
        # # Existing column validation.
        # result = self._validate_columns(
        #     query,
        #     referenced_tables,
        #     table_aliases,
        #     cte_output_columns,
        #     subquery_output_columns
        # )
        #
        # if result:
        #     return result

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
        # OFFSET security
        # ------------------------------------------

        result = self._validate_offset(
            query,
            referenced_tables
        )

        if result is not None:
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
