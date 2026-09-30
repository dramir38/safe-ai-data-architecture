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
    "SELECT title FROM film; DELETE FROM rental;"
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
