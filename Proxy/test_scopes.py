from sqlglot.optimizer.scope import traverse_scope
from sqlglot import parse_one, exp
from Proxy.sql_validator import SQLValidator
from sqlglot.optimizer.scope import Scope

validator = SQLValidator()

test_queries = [
    ("Simple SELECT", "SELECT title FROM film"),
    ("Unauthorized column", "SELECT last_update FROM film"),
    (
        "JOIN",
        """
        SELECT f.title, c.name
        FROM film AS f
        JOIN film_category AS fc
            ON f.film_id = fc.film_id
        JOIN category AS c
            ON fc.category_id = c.category_id
        """
    ),
    (
        "Correlated subquery",
        """
        SELECT f.title
        FROM film AS f
        WHERE EXISTS (
            SELECT 1
            FROM inventory AS i
            WHERE i.film_id = f.film_id
        )
        """
    ),
    (
        "CTE exposed column",
        """
        WITH film_info AS (
            SELECT title FROM film
        )
        SELECT film_info.title
        FROM film_info
        """
    ),
    (
        "CTE nonexistent column",
        """
        WITH film_info AS (
            SELECT title FROM film
        )
        SELECT film_info.last_update
        FROM film_info
        """
    ),

    (
        "CTE renamed column",
        """
        WITH film_info AS (
            SELECT title AS movie_title FROM film
        )
        SELECT film_info.movie_title
        FROM film_info
        """
    ),
    (
        "Derived table exposed column",
        """
        SELECT movie.title
        FROM (
            SELECT title FROM film
        ) AS movie
        """
    ),
    (
        "Derived table nonexistent column",
        """
        SELECT movie.last_update
        FROM (
            SELECT title FROM film
        ) AS movie
        """
    ),
    (
        "CTE explicit column list",
        """
        WITH film_info(movie_title) AS (
            SELECT title FROM film
        )
        SELECT film_info.movie_title
        FROM film_info
        """
    ),
    (
        "CTE explicit column list - invalid reference",
        """
        WITH film_info(movie_title) AS (
            SELECT title FROM film
        )
        SELECT film_info.title
        FROM film_info
        """
    ),
    (
        "Undefined table alias",
        """
        SELECT x.title
        FROM film f
        """
    ),
    (
        "Correlated subquery - restricted outer column",
        """
        SELECT f.title
        FROM film f
        WHERE EXISTS (
            SELECT 1
            FROM inventory i
            WHERE i.film_id = f.last_update
        )
        """
    ),
    (
        "Correlated subquery - outer column only in subquery",
        """
        SELECT 1
        FROM film f
        WHERE EXISTS (
            SELECT 1
            FROM inventory i
            WHERE i.film_id = f.last_update
        )
        """
    ),
    (
        "Nested correlated subquery - restricted outer column",
        """
        SELECT 1
        FROM film f
        WHERE EXISTS (
            SELECT 1
            FROM inventory i
            WHERE EXISTS (
                SELECT 1
                FROM rental r
                WHERE r.inventory_id = i.inventory_id
                  AND r.customer_id = f.last_update
            )
        )
        """
    ),
    (
        "Ambiguous unqualified column",
        """
        SELECT film_id
        FROM film f
        JOIN inventory i ON f.film_id = i.film_id
        """
    ),
    (
        "CTE unqualified nonexistent column",
        """
        WITH film_info AS (
            SELECT title FROM film
        )
        SELECT last_update
        FROM film_info
        """
    ),
    (
        "Nonexistent physical table column",
        """
        SELECT f.nonexistent_column
        FROM film f
        """
    ),
    (
        "Unresolved column without FROM",
        """
        SELECT title
        """
    ),
    (
        "CTE unqualified valid column",
        """
        WITH film_info AS (
            SELECT title FROM film
        )
        SELECT title
        FROM film_info
        """
    ),
    (
        "Derived table unqualified valid column",
        """
        SELECT movie_title
        FROM (
            SELECT title AS movie_title
            FROM film
        ) AS movie
        """
    ),
    (
        "Derived table unqualified nonexistent column",
        """
        SELECT last_update
        FROM (
            SELECT title AS movie_title
            FROM film
        ) AS movie
        """
    ),
    (
        "UNION with restricted column",
        """
        SELECT title FROM film
        UNION
        SELECT last_update FROM film
        """
    ),
    (
        "UNION with allowed columns",
        """
        SELECT title FROM film
        UNION
        SELECT first_name FROM actor
        """
    ),
    (
        "CTE containing UNION",
        """
        WITH names AS (
            SELECT title AS name FROM film
            UNION
            SELECT first_name AS name FROM actor
        )
        SELECT names.name
        FROM names
        """
    ),
    (
        "UNION mismatched column counts",
        """
        SELECT title FROM film
        UNION
        SELECT first_name, last_name FROM actor
        """
    ),
    (
        "CTE UNION with restricted column",
        """
        WITH names AS (
            SELECT title AS name FROM film
            UNION
            SELECT last_update AS name FROM film
        )
        SELECT names.name
        FROM names
        """
    ),
    (
        "EXCEPT with restricted column",
        """
        SELECT title FROM film
        EXCEPT
        SELECT last_update FROM film
        """
    ),
    (
        "INTERSECT with allowed columns",
        """
        SELECT title FROM film
        INTERSECT
        SELECT first_name FROM actor
        """
    ),
    (
        "INTERSECT mismatched column counts",
        """
        SELECT title FROM film
        INTERSECT
        SELECT first_name, last_name FROM actor
        """
    ),
    (
        "EXCEPT mismatched column counts",
        """
        SELECT title FROM film
        EXCEPT
        SELECT first_name, last_name FROM actor
        """
    ),
    (
        "Correlated subquery - unqualified restricted column",
        """
        SELECT f.title
        FROM film AS f
        WHERE EXISTS (
            SELECT 1
            FROM inventory AS i
            WHERE i.film_id = f.film_id
              AND last_update IS NOT NULL
        )
        """
    ),
    (
        "Correlated subquery - unqualified valid outer column",
        """
        SELECT f.title
        FROM film AS f
        WHERE EXISTS (
            SELECT 1
            FROM inventory AS i
            WHERE i.film_id = film_id
              AND title IS NOT NULL
        )
        """
    ),
    (
        "Correlated subquery - restricted column shadowing",
        """
        SELECT f.title
        FROM film AS f
        WHERE EXISTS (
            SELECT 1
            FROM inventory AS i
            WHERE last_update IS NOT NULL
        )
        """
    ),
    (
        "Correlated subquery - valid qualified outer column",
        """
        SELECT f.title
        FROM film AS f
        WHERE EXISTS (
            SELECT 1
            FROM inventory AS i
            WHERE i.film_id = f.film_id
              AND f.title IS NOT NULL
        )
        """
    ),
    (
        "Correlated subquery - nonexistent qualified outer column",
        """
        SELECT f.title
        FROM film AS f
        WHERE EXISTS (
            SELECT 1
            FROM inventory AS i
            WHERE i.film_id = f.nonexistent_column
        )
        """
    ),
]

for name, sql in test_queries:
    print(f"\n{'=' * 50}")
    print(f"TEST: {name}")
    print("=" * 50)

    query = parse_one(sql, read="postgres")
    if name.startswith("CTE"):
        for scope in traverse_scope(query):
            print("\nScope:", scope.expression.sql())

            for alias, source in scope.sources.items():
                print("Source:", alias, type(source).__name__)

                if isinstance(source, Scope):
                    print(
                        "Source output expressions:",
                        [
                            expression.sql()
                            for expression in source.expression.expressions
                        ]
                    )

                    print("Scope type:", source.scope_type)
                    cte = source.expression.parent

                    if isinstance(cte, exp.CTE):
                        alias = cte.args.get("alias")

                        if alias is not None:
                            print("CTE alias:", alias.sql())
                            print(
                                "Declared columns:",
                                [
                                    column.name
                                    for column in alias.args.get("columns") or []
                                ]
                            )
                    print(
                        "Source alias:",
                        source.expression.parent.sql()
                        if source.expression.parent else None
                    )

    if name in (
            "Correlated subquery - outer column only in subquery",
            "Correlated subquery - unqualified valid outer column",
    ):
        for scope in traverse_scope(query):
            print("\nScope:", scope.expression.sql())
            print("Sources:", list(scope.sources.keys()))
            print("Columns:", [column.sql() for column in scope.columns])
            print("Local columns:", [column.sql() for column in scope.local_columns])
            print("External columns:", [column.sql() for column in scope.external_columns])

    result = validator._validate_set_operations(query)

    if result is None:
        result = validator._validate_columns_by_scope(query)

    if result is not None:
        print("Result:", result.allowed, result.reason)
    else:
        print("Result: No validation errors reported")
