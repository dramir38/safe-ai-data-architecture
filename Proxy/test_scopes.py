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
    (
        "Nested query - reused table alias",
        """
        SELECT f.title
        FROM film AS f
        WHERE EXISTS (
            SELECT 1
            FROM inventory AS f
            WHERE f.film_id = 1
        )
        """
    ),
    (
        "Nested query - reused alias with restricted column",
        """
        SELECT f.title
        FROM film AS f
        WHERE EXISTS (
            SELECT 1
            FROM inventory AS f
            WHERE f.last_update IS NOT NULL
        )
        """
    ),
    (
        "Nested query - reused alias with outer-only column",
        """
        SELECT f.title
        FROM film AS f
        WHERE EXISTS (
            SELECT 1
            FROM inventory AS f
            WHERE f.title IS NOT NULL
        )
        """
    ),
    (
        "Correlated subquery - qualified outer CTE column",
        """
        WITH film_info AS (
            SELECT film_id, title
            FROM film
        )
        SELECT fi.title
        FROM film_info AS fi
        WHERE EXISTS (
            SELECT 1
            FROM inventory AS i
            WHERE i.film_id = fi.film_id
        )
        """
    ),
    (
        "Correlated subquery - unexposed outer CTE column",
        """
        WITH film_info AS (
            SELECT film_id, title
            FROM film
        )
        SELECT fi.title
        FROM film_info AS fi
        WHERE EXISTS (
            SELECT 1
            FROM inventory AS i
            WHERE i.film_id = fi.last_update
        )
        """
    ),
    (
        "Correlated subquery - qualified outer derived table column",
        """
        SELECT movie.title
        FROM (
            SELECT film_id, title
            FROM film
        ) AS movie
        WHERE EXISTS (
            SELECT 1
            FROM inventory AS i
            WHERE i.film_id = movie.film_id
        )
        """
    ),
    (
        "Correlated subquery - unexposed outer derived table column",
        """
        SELECT movie.title
        FROM (
            SELECT film_id, title
            FROM film
        ) AS movie
        WHERE EXISTS (
            SELECT 1
            FROM inventory AS i
            WHERE i.film_id = movie.last_update
        )
        """
    ),
    (
        "Correlated subquery - explicitly renamed outer CTE column",
        """
        WITH film_info(movie_id, movie_title) AS (
            SELECT film_id, title
            FROM film
        )
        SELECT fi.movie_title
        FROM film_info AS fi
        WHERE EXISTS (
            SELECT 1
            FROM inventory AS i
            WHERE i.film_id = fi.movie_id
        )
        """
    ),
    (
        "Correlated subquery - original CTE column name after renaming",
        """
        WITH film_info(movie_id, movie_title) AS (
            SELECT film_id, title
            FROM film
        )
        SELECT fi.movie_title
        FROM film_info AS fi
        WHERE EXISTS (
            SELECT 1
            FROM inventory AS i
            WHERE i.film_id = fi.film_id
        )
        """
    ),
    (
        "CTE - mismatched explicit column count",
        """
        WITH film_info(movie_id, movie_title, extra_column) AS (
            SELECT film_id, title
            FROM film
        )
        SELECT movie_id
        FROM film_info
        """
    ),
    (
        "CTE - fewer declared columns than returned",
        """
        WITH film_info(movie_id) AS (
            SELECT film_id, title
            FROM film
        )
        SELECT movie_id
        FROM film_info
        """
    ),
    (
        "CTE UNION - mismatched declared column count",
        """
        WITH film_info(movie_id, movie_title) AS (
            SELECT film_id FROM film
            UNION
            SELECT film_id FROM inventory
        )
        SELECT movie_id
        FROM film_info
        """
    ),
    (
        "CTE UNION - valid explicit column names",
        """
        WITH film_info(movie_id) AS (
            SELECT film_id FROM film
            UNION
            SELECT film_id FROM inventory
        )
        SELECT movie_id
        FROM film_info
        """
    ),
    (
        "Schema-qualified table - unauthorized schema",
        """
        SELECT film.title
        FROM private.film
        """
    ),
    (
        "Schema-qualified table - authorized public schema",
        """
        SELECT film.title
        FROM public.film
        """
    ),
    (
        "Database-qualified table reference",
        """
        SELECT film.title
        FROM other_database.public.film
        """
    ),
    (
        "Schema-qualified table - quoted uppercase schema",
        """
        SELECT film.title
        FROM "PUBLIC".film
        """
    ),
    (
        "Quoted uppercase table name",
        """
        SELECT "FILM".title
        FROM "FILM"
        """
    ),
    (
        "Quoted uppercase column name",
        """
        SELECT film."TITLE"
        FROM film
        """
    ),
    (
        "Recursive CTE",
        """
        WITH RECURSIVE numbers(n) AS (
            SELECT 1
            UNION ALL
            SELECT n + 1
            FROM numbers
            WHERE n < 10
        )
        SELECT n
        FROM numbers
        """
    ),
    (
        "Nested recursive CTE",
        """
        SELECT film.title
        FROM film
        WHERE film.film_id IN (
            WITH RECURSIVE ids(n) AS (
                SELECT 1
                UNION ALL
                SELECT n + 1
                FROM ids
                WHERE n < 10
            )
            SELECT n FROM ids
        )
        """
    ),
    (
        "LATERAL subquery",
        """
        SELECT f.title, movie_info.film_id
        FROM film AS f
        CROSS JOIN LATERAL (
            SELECT f.film_id
        ) AS movie_info
        """
    ),
    (
        "Nested LATERAL subquery",
        """
        SELECT f.title
        FROM film AS f
        WHERE EXISTS (
            SELECT 1
            FROM inventory AS i
            CROSS JOIN LATERAL (
                SELECT i.film_id AS movie_id
            ) AS movie_info
            WHERE movie_info.movie_id = f.film_id
        )
        """
    ),
]

print("\nFULL FUNCTION AST DEBUG")

sql = """
SELECT public.count(film_id)
FROM film
"""

query = parse_one(sql, read="postgres")

print(query.to_s())

for function in query.find_all(exp.Func):
    print("\nFunction:", function.sql())
    print("Parent type:", type(function.parent).__name__)
    print("Parent SQL:", function.parent.sql())

print("\nJOIN USING DEBUG")
sql = """
SELECT f.title
FROM film AS f
JOIN inventory AS i USING (film_id)
"""
query = parse_one(sql, read="postgres")
for scope in traverse_scope(query):
    print("Scope:", scope.expression.sql())
    print("Sources:", list(scope.sources.keys()))

    for join in scope.expression.args.get("joins") or []:
        print("Join target:", join.this.sql())
        print("USING columns:", [
            column.name
            for column in join.args.get("using") or []
        ])

having_sql = """
SELECT rating, COUNT(film_id)
FROM film
GROUP BY rating
HAVING MAX(last_update) IS NOT NULL
"""
having_query = parse_one(having_sql, read="postgres")
for scope in traverse_scope(having_query):
    print("\nHAVING DEBUG")
    print("Scope columns:", [col.sql() for col in scope.columns])
    print("All AST columns:", [
        col.sql() for col in scope.expression.find_all(exp.Column)
    ])
    print("HAVING columns:", [
        col.sql()
        for col in scope.expression.args["having"].find_all(exp.Column)
    ])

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

    result = validator._validate_recursive_ctes(query)

    if result is None:
        result = validator._validate_lateral(query)

    if result is None:
        result = validator._validate_table_schemas(query)

    if result is None:
        result = validator._validate_set_operations(query)

    if result is None:
        result = validator._validate_cte_column_counts(query)

    if result is None:
        result = validator._validate_columns_by_scope(query)

    if result is not None:
        print("Result:", result.allowed, result.reason)
    else:
        print("Result: No validation errors reported")
