from sql_validator import SQLValidator


validator = SQLValidator()


test_queries = [

    # -----------------------------------------
    # SHOULD PASS
    # -----------------------------------------

    "SELECT title, rental_rate FROM film;",

    "SELECT film.title, film.rating FROM film;",

    "SELECT amount, payment_date FROM payment;",

    """
    SELECT film.title, category.name
    FROM film
    JOIN film_category
        ON film.film_id = film_category.film_id
    JOIN category
        ON film_category.category_id = category.category_id;
    """,
    # Aggregate reporting
    "SELECT COUNT(*) FROM rental;",

    "SELECT COUNT(rental_id) FROM rental;",

    "SELECT SUM(amount) FROM payment;",

    "SELECT AVG(rental_rate) FROM film;",

    """
    SELECT category.name, COUNT(film.film_id)
    FROM category
    JOIN film_category
        ON category.category_id = film_category.category_id
    JOIN film
        ON film_category.film_id = film.film_id
    GROUP BY category.name;
    """,

    # Simple table alias
    """
    SELECT f.title, f.rating
    FROM film AS f;
    """,

    # Aggregate with table alias and output alias
    """
    SELECT
        p.customer_id,
        SUM(p.amount) AS total_spent
    FROM payment AS p
    GROUP BY p.customer_id;
    """,

    # Multiple table aliases
    """
    SELECT f.title, c.name
    FROM film AS f
    JOIN film_category AS fc
        ON f.film_id = fc.film_id
    JOIN category AS c
        ON fc.category_id = c.category_id;
    """,
    # CTE reporting query
    """
    WITH revenue AS (
        SELECT
            customer_id,
            SUM(amount) AS total
        FROM payment
        GROUP BY customer_id
    )
    SELECT customer_id, total
    FROM revenue;
    """,
    #
    """
    SELECT AVG(p.amount)
    FROM (
        SELECT amount
        FROM payment
    ) AS p;
    """,
    # Testing allowed functions
    "SELECT MIN(rental_rate) FROM film;",
    "SELECT MAX(rental_rate) FROM film;",
    # -----------------------------------------
    # SHOULD FAIL
    # -----------------------------------------

    # Unauthorized table
    "SELECT email FROM customer;",

    # Wildcard
    "SELECT * FROM film;",

    # Invalid column
    "SELECT secret_column FROM film;",

    # Explicit invalid column
    "SELECT film.secret_column FROM film;",

    # Modification
    "DELETE FROM rental;",

    # Multiple statements
    "SELECT title FROM film; DELETE FROM rental;",

    # Unqualified columns with multiple tables
    """
    SELECT title, name
    FROM film
    JOIN film_category
        ON film.film_id = film_category.film_id
    JOIN category
        ON film_category.category_id = category.category_id;
    """,

    # Qualified wildcard
    "SELECT film.* FROM film;",

    # Alias must not hide an unauthorized table
    """
    SELECT c.email
    FROM customer AS c;
    """,

    # Alias must not hide an unauthorized column
    """
    SELECT f.secret_column
    FROM film AS f;
    """,
    # CTE attempting to access an unauthorized physical table
    """
    WITH private_customers AS (
        SELECT email
        FROM customer
    )
    SELECT email
    FROM private_customers;
    """,
    """
    SELECT c.email
    FROM (
        SELECT email
        FROM customer
    ) AS c;
    """,
    # An attempt to request a column the subquery didn't expose
    """
    SELECT p.payment_date
    FROM (
        SELECT amount
        FROM payment
    ) AS p;
    """,
    # Testing denied functions
    "SELECT UPPER(title) FROM film;",
    "SELECT LENGTH(title) FROM film;",
    "SELECT COUNT(UPPER(title)) FROM film;",
]


for sql in test_queries:

    result = validator.validate(sql)

    print("=" * 70)
    print("SQL:")
    print(sql.strip())

    print("\nAllowed:", result.allowed)
    print("Reason:", result.reason)

    if result.tables:
        print("Tables:", result.tables)

    if result.columns:
        print("Columns:", result.columns)


print("=" * 70)
