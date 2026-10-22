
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
    (
        "Blocked: recursive CTE",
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
        """,
        False
    ),
    (
        "Blocked: LATERAL subquery",
        """
        SELECT f.title, movie_info.film_id
        FROM film AS f
        CROSS JOIN LATERAL (
            SELECT f.film_id
        ) AS movie_info
        """,
        False
    ),
    (
        "Blocked: unauthorized schema",
        """
        SELECT film.title
        FROM private.film
        """,
        False
    ),
    (
        "Allowed: authorized public schema",
        """
        SELECT film.title
        FROM public.film
        """,
        True
    ),
    (
        "Blocked: UNION mismatched column counts",
        """
        SELECT film_id, title
        FROM film
        UNION
        SELECT film_id
        FROM inventory
        """,
        False
    ),
    (
        "Blocked: CTE mismatched column counts",
        """
        WITH film_info(movie_id, movie_title, extra_column) AS (
            SELECT film_id, title
            FROM film
        )
        SELECT movie_id
        FROM film_info
        """,
        False
    ),
    (
        "Blocked: restricted column through nested CTEs",
        """
        WITH first_cte AS (
            SELECT film_id, last_update
            FROM film
        ),
        second_cte AS (
            SELECT film_id
            FROM first_cte
        )
        SELECT film_id
        FROM second_cte
        """,
        False
    ),
    (
        "Blocked: restricted column in unused CTE",
        """
        WITH unused_cte AS (
            SELECT last_update
            FROM film
        )
        SELECT title
        FROM film
        """,
        False
    ),
    (
        "Blocked: restricted column in scalar subquery",
        """
        SELECT
            title,
            (SELECT MAX(last_update) FROM film) AS latest_update
        FROM film
        """,
        False
    ),
    (
        "Blocked: restricted column in ORDER BY",
        """
        SELECT title
        FROM film
        ORDER BY last_update
        """,
        False
    ),
    (
        "Blocked: restricted column in GROUP BY",
        """
        SELECT COUNT(film_id)
        FROM film
        GROUP BY last_update
        """,
        False
    ),
    (
        "Blocked: restricted column in HAVING",
        """
        SELECT rating, COUNT(film_id)
        FROM film
        GROUP BY rating
        HAVING MAX(last_update) IS NOT NULL
        """,
        False
    ),
    (
        "Allowed: nested subquery in HAVING",
        """
        SELECT f.rating, COUNT(f.film_id)
        FROM film AS f
        GROUP BY f.rating
        HAVING COUNT(f.film_id) > (
            SELECT COUNT(i.inventory_id)
            FROM inventory AS i
        )
        """,
        True
    ),
    (
        "Blocked: restricted column in nested HAVING subquery",
        """
        SELECT f.rating, COUNT(f.film_id)
        FROM film AS f
        GROUP BY f.rating
        HAVING COUNT(f.film_id) > (
            SELECT COUNT(i.inventory_id)
            FROM inventory AS i
            WHERE i.last_update IS NOT NULL
        )
        """,
        False
    ),
    (
        "Blocked: restricted column in WHERE",
        """
        SELECT title
        FROM film
        WHERE last_update IS NOT NULL
        """,
        False
    ),
    (
        "Blocked: restricted column in JOIN condition",
        """
        SELECT f.title
        FROM film AS f
        JOIN inventory AS i
            ON f.film_id = i.film_id
            AND i.last_update IS NOT NULL
        """,
        False
    ),
    (
        "Allowed: JOIN USING authorized column",
        """
        SELECT film.title
        FROM film
        JOIN inventory USING (film_id)
        """,
        True
    ),
    (
        "Blocked: restricted column in JOIN USING",
        """
        SELECT film.title
        FROM film
        JOIN inventory USING (last_update)
        """,
        False
    ),
    (
        "Allowed: JOIN USING with unrelated nested table",
        """
        SELECT p.payment_id
        FROM payment AS p
        JOIN rental AS r USING (rental_id)
        WHERE EXISTS (
            SELECT 1
            FROM film AS f
            WHERE f.film_id = r.inventory_id
        )
        """,
        True
    ),
    (
        "Allowed: JOIN USING ignores unrelated restricted column",
        """
        SELECT f.film_id
        FROM film AS f
        JOIN inventory AS i USING (film_id)
        WHERE EXISTS (
            SELECT 1
            FROM film_actor AS fa
            WHERE fa.film_id = f.film_id
        )
        """,
        True
    ),
    (
        "Allowed: JOIN USING with CTE",
        """
        WITH film_inventory AS (
            SELECT inventory_id, film_id
            FROM inventory
        )
        SELECT f.title
        FROM film AS f
        JOIN film_inventory AS fi USING (film_id)
        """,
        True
    ),
    (
        "Blocked: JOIN USING restricted CTE column",
        """
        WITH film_data AS (
            SELECT film_id, last_update
            FROM film
        )
        SELECT i.inventory_id
        FROM inventory AS i
        JOIN film_data AS fd USING (last_update)
        """,
        False
    ),
    (
        "Allowed: JOIN USING with derived table",
        """
        SELECT f.title
        FROM film AS f
        JOIN (
            SELECT film_id, inventory_id
            FROM inventory
        ) AS i USING (film_id)
        """,
        True
    ),
    (
        "Blocked: JOIN USING restricted derived-table column",
        """
        SELECT f.title
        FROM film AS f
        JOIN (
            SELECT film_id, last_update
            FROM inventory
        ) AS i USING (last_update)
        """,
        False
    ),
    (
        "Allowed: multiple JOIN USING clauses",
        """
        SELECT f.title, i.inventory_id
        FROM film AS f
        JOIN film_actor AS fa USING (film_id)
        JOIN inventory AS i USING (film_id)
        """,
        True
    ),
    (
        "Allowed: multiple JOIN USING different columns",
        """
        SELECT f.title, i.inventory_id, r.rental_id
        FROM film AS f
        JOIN inventory AS i USING (film_id)
        JOIN rental AS r USING (inventory_id)
        """,
        True
    ),
    (
        "Allowed: JOIN USING after repeated join column",
        """
        SELECT f.title, i.inventory_id
        FROM film AS f
        JOIN film_actor AS fa USING (film_id)
        JOIN inventory AS i USING (film_id)
        """,
        True
    ),
    (
        "Allowed: JOIN USING after JOIN ON",
        """
        SELECT f.title, i.inventory_id, r.rental_id
        FROM film AS f
        JOIN inventory AS i
            ON f.film_id = i.film_id
        JOIN rental AS r USING (inventory_id)
        """,
        True
    ),
    (
        "Blocked: restricted JOIN USING after JOIN ON",
        """
        SELECT f.title
        FROM film AS f
        JOIN inventory AS i
            ON f.film_id = i.film_id
        JOIN film_actor AS fa
            USING (last_update)
        """,
        False
    ),
    (
        "Blocked: nonexistent JOIN USING column",
        """
        SELECT f.title
        FROM film AS f
        JOIN inventory AS i USING (customer_id)
        """,
        False
    ),
    (
        "Blocked: restricted column in aggregate FILTER",
        """
        SELECT
            COUNT(film_id) FILTER (
                WHERE last_update IS NOT NULL
            )
        FROM film
        """,
        False
    ),
    (
        "Blocked: restricted column in window PARTITION BY",
        """
        SELECT
            film_id,
            ROW_NUMBER() OVER (
                PARTITION BY last_update
                ORDER BY film_id
            ) AS row_num
        FROM film
        """,
        False
    ),
    (
        "Blocked: restricted column in window ORDER BY",
        """
        SELECT
            film_id,
            COUNT(film_id) OVER (
                PARTITION BY rating
                ORDER BY last_update
            ) AS running_count
        FROM film
        """,
        False
    ),
    (
        "Blocked: ambiguous duplicate CTE output columns",
        """
        WITH film_data AS (
            SELECT film_id, title AS film_id
            FROM film
        )
        SELECT film_id
        FROM film_data
        """,
        False
    ),
    (
        "Blocked: duplicate explicit CTE column aliases",
        """
        WITH film_data(film_id, film_id) AS (
            SELECT film_id, title
            FROM film
        )
        SELECT film_id
        FROM film_data
        """,
        False
    ),
    (
        "Blocked: duplicate explicit derived-table column aliases",
        """
        SELECT d.film_id
        FROM (
            SELECT film_id, title
            FROM film
        ) AS d(film_id, film_id)
        """,
        False
    ),
    (
        "Allowed: derived table with explicit column aliases",
        """
        SELECT d.movie_id
        FROM (
            SELECT film_id, title
            FROM film
        ) AS d(movie_id, movie_title)
        """,
        True
    ),
    (
        "Blocked: original column name hidden by derived-table aliases",
        """
        SELECT d.film_id
        FROM (
            SELECT film_id, title
            FROM film
        ) AS d(movie_id, movie_title)
        """,
        False
    ),
    (
        "Allowed: unqualified derived-table column alias",
        """
        SELECT movie_id
        FROM (
            SELECT film_id, title
            FROM film
        ) AS d(movie_id, movie_title)
        """,
        True
    ),
    (
        "Blocked: unqualified original column hidden by derived-table aliases",
        """
        SELECT film_id
        FROM (
            SELECT film_id, title
            FROM film
        ) AS d(movie_id, movie_title)
        """,
        False
    ),
    (
        "Blocked: inner restricted column shadows outer column",
        """
        SELECT f.film_id
        FROM film AS f
        WHERE EXISTS (
            SELECT 1
            FROM rental AS r
            WHERE last_update IS NOT NULL
              AND r.inventory_id = f.film_id
        )
        """,
        False
    ),
    (
        "Allowed: unqualified outer column in correlated subquery",
        """
        SELECT f.title
        FROM film AS f
        WHERE EXISTS (
            SELECT 1
            FROM category AS c
            WHERE film_id = f.film_id
        )
        """,
        True
    ),
    (
        "Allowed: inner column shadows outer column",
        """
        SELECT f.film_id
        FROM film AS f
        WHERE EXISTS (
            SELECT 1
            FROM inventory AS i
            WHERE film_id = f.film_id
        )
        """,
        True
    ),
    (
        "Blocked: restricted column through PostgreSQL cast",
        """
        SELECT last_update::text
        FROM film
        """,
        False
    ),
    (
        "Allowed: authorized column through PostgreSQL cast",
        """
        SELECT film_id::text
        FROM film
        """,
        True
    ),
    (
        "Blocked: unauthorized function inside PostgreSQL cast",
        """
        SELECT pg_sleep(1)::text
        FROM film
        """,
        False
    ),
    (
        "Blocked: unauthorized function nested inside allowed aggregate",
        """
        SELECT COUNT(pg_sleep(1))
        FROM film
        """,
        False
    ),
    (
        "Allowed: nested authorized aggregate expression",
        """
        SELECT COUNT(film_id::text)
        FROM film
        """,
        True
    ),
    (
        "Blocked: schema-qualified function call",
        """
        SELECT public.count(film_id)
        FROM film
        """,
        False
    ),
    (
        "Blocked: nested schema-qualified function",
        """
        SELECT COUNT(public.sum(film_id))
        FROM film
        """,
        False
    ),
    (
        "Blocked: pg_catalog-qualified function",
        """
        SELECT pg_catalog.count(film_id)
        FROM film
        """,
        False
    ),
    (
        "Blocked: three-part qualified function call",
        """
        SELECT mydb.public.count(film_id)
        FROM film
        """,
        False
    ),
    (
        "Blocked: schema-qualified function in WHERE",
        """
        SELECT film_id
        FROM film
        WHERE public.count(film_id) > 0
        """,
        False
    ),
    (
        "Blocked: PostgreSQL system information function",
        """
        SELECT current_database()
        FROM film
        """,
        False
    ),
    (
        "Blocked: PostgreSQL CURRENT_USER expression",
        """
        SELECT CURRENT_USER
        FROM film
        """,
        False
    ),
    (
        "Blocked: PostgreSQL VERSION function",
        """
        SELECT version()
        FROM film
        """,
        False
    ),
    (
        "Blocked: unauthorized collation expression",
        """
        SELECT title COLLATE "C"
        FROM film
        """,
        False
    ),
    (
        "Blocked: standalone VALUES statement",
        """
        VALUES (1), (2)
        """,
        False
    ),
    (
        "Blocked: PostgreSQL TABLE shorthand",
        """
        TABLE film
        """,
        False
    ),
    (
        "Blocked: restricted column in ORDER BY expression",
        """
        SELECT title
        FROM film
        ORDER BY LENGTH(last_update::text)
        """,
        False
    ),
    (
        "Blocked: restricted column inside allowed aggregate",
        """
        SELECT COUNT(last_update)
        FROM film
        """,
        False
    ),
    (
        "Blocked: restricted column renamed through CTE",
        """
        WITH film_data AS (
            SELECT last_update AS update_info
            FROM film
        )
        SELECT update_info
        FROM film_data
        """,
        False
    ),
    (
        "Blocked: restricted column renamed through derived table",
        """
        SELECT film_data.update_info
        FROM (
            SELECT last_update AS update_info
            FROM film
        ) AS film_data
        """,
        False
    ),
    (
        "Blocked: restricted column in DISTINCT ON",
        """
        SELECT DISTINCT ON (last_update) title
        FROM film
        """,
        False
    ),
    (
        "Blocked: nested LIMIT exceeds maximum",
        """
        SELECT film_data.title
        FROM (
            SELECT title
            FROM film
            LIMIT 5000
        ) AS film_data
        """,
        False
    ),
    (
        "Blocked: excessive LIMIT on UNION result",
        """
        SELECT title FROM film
        UNION
        SELECT title FROM film
        LIMIT 5000
        """,
        False
    ),
    (
        "Blocked: excessive OFFSET",
        """
        SELECT title
        FROM film
        LIMIT 10 OFFSET 1000000
        """,
        False
    ),
    (
        "Blocked: excessive OFFSET inside derived table",
        """
        SELECT film_data.title
        FROM (
            SELECT title
            FROM film
            LIMIT 10 OFFSET 1000000
        ) AS film_data
        """,
        False
    ),
    (
        "Blocked: SELECT INTO creates a table",
        """
        SELECT title
        INTO TEMP TABLE copied_films
        FROM film
        """,
        False
    ),
    (
        "Blocked: SELECT INTO using authorized table name",
        """
        SELECT title
        INTO TEMP TABLE film
        FROM film
        """,
        False
    ),
    (
        "Blocked: SELECT INTO inside CTE",
        """
        WITH film_data AS (
            SELECT title
            INTO TEMP TABLE film
            FROM film
        )
        SELECT title
        FROM film_data
        """,
        False
    ),
    (
        "Blocked: SELECT INTO permanent table",
        """
        SELECT title
        INTO film
        FROM film
        """,
        False
    ),
    (
        "Blocked: FOR UPDATE inside CTE",
        """
        WITH locked_films AS (
            SELECT film_id, title
            FROM film
            FOR UPDATE
        )
        SELECT title
        FROM locked_films
        """,
        False
    ),
    (
        "Blocked: cast to unauthorized PostgreSQL type",
        """
        SELECT title::regclass
        FROM film
        """,
        False
    ),
    (
        "Blocked: cast to custom schema type",
        """
        SELECT title::public.custom_type
        FROM film
        """,
        False
    ),
    (
        "Blocked: excessive VARCHAR cast length",
        """
        SELECT title::VARCHAR(1000000)
        FROM film
        """,
        False
    ),
    (
        "Allowed: VARCHAR cast within length limit",
        """
        SELECT title::VARCHAR(50)
        FROM film
        """,
        True
    ),
    (
        "Blocked: excessive NUMERIC precision",
        """
        SELECT rental_rate::NUMERIC(1000,2)
        FROM film
        """,
        False
    ),
    (
        "Allowed: NUMERIC cast with valid precision and scale",
        """
        SELECT rental_rate::NUMERIC(10,2)
        FROM film
        """,
        True
    ),
    (
        "Blocked: excessive CHAR cast length",
        """
        SELECT title::CHAR(1000000)
        FROM film
        """,
        False
    ),
    (
        "Blocked: unexpected parameters on TEXT cast",
        """
        SELECT title::TEXT(1000000)
        FROM film
        """,
        False
    ),
    (
        "Allowed: TEXT cast without parameters",
        """
        SELECT title::TEXT
        FROM film
        """,
        True
    ),
    (
        "Blocked: excessive VARCHAR length using CAST syntax",
        """
        SELECT CAST(title AS VARCHAR(1000000))
        FROM film
        """,
        False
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
