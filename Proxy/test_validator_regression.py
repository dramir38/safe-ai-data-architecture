
from Proxy.sql_validator import SQLValidator

validator = SQLValidator()

test_cases = [
    (
        "Allowed: simple SELECT",
        "SELECT title FROM film",
        True,
    ),
    (
        "Blocked: unauthorized column",
        "SELECT last_update FROM film",
        False,
    ),
    (
        "Allowed: JOIN",
        """
        SELECT f.title, c.name
        FROM film AS f
        JOIN film_category AS fc
            ON f.film_id = fc.film_id
        JOIN category AS c
            ON fc.category_id = c.category_id
        """,
        True,
    ),
    (
        "Blocked: restricted column through CTE",
        """
        WITH hidden AS (
            SELECT last_update AS updated
            FROM film
        )
        SELECT updated FROM hidden
        """,
        False,
    ),
    (
        "Allowed: CTE",
        """
        WITH film_info AS (
            SELECT title FROM film
        )
        SELECT title FROM film_info
        """,
        True,
    ),
    (
        "Allowed: derived table",
        """
        SELECT movie.title
        FROM (
            SELECT title FROM film
        ) AS movie
        """,
        True,
    ),
    (
        "Blocked: restricted column through derived table",
        """
        SELECT movie.updated
        FROM (
            SELECT last_update AS updated FROM film
        ) AS movie
        """,
        False,
    ),
    (
        "Allowed: correlated subquery",
        """
        SELECT f.title
        FROM film AS f
        WHERE EXISTS (
            SELECT 1
            FROM inventory AS i
            WHERE i.film_id = f.film_id
        )
        """,
        True,
    ),
    (
        "Blocked: correlated restricted column",
        """
        SELECT f.title
        FROM film AS f
        WHERE EXISTS (
            SELECT 1
            FROM inventory AS i
            WHERE i.film_id = f.last_update
        )
        """,
        False,
    ),
    (
        "Blocked: DELETE",
        "DELETE FROM film",
        False,
    ),
    (
        "Blocked: wildcard",
        "SELECT * FROM film",
        False,
    ),
    (
        "Blocked: unauthorized function",
        "SELECT pg_sleep(10)",
        False,
    ),
    (
        "Blocked: ambiguous unqualified column",
        """
        SELECT film_id
        FROM film AS f
        JOIN inventory AS i
            ON f.film_id = i.film_id
        """,
        False,
    ),
]

failures = 0

for name, sql, expected in test_cases:
    result = validator.validate(sql)
    passed = result.allowed == expected

    print(f"{'PASS' if passed else 'FAIL'} | {name}")

    if not passed:
        failures += 1
        print(f"  Expected allowed={expected}")
        print(f"  Actual allowed={result.allowed}")
        print(f"  Reason: {result.reason}")

print(f"\n{len(test_cases) - failures}/{len(test_cases)} tests passed")

if failures:
    raise SystemExit(1)
