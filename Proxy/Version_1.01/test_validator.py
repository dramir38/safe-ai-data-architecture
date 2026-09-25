from sql_validator import SQLValidator


# Create an instance of our validator
validator = SQLValidator()


# Queries used to test different security rules
test_queries = [
    # 1. Normal allowed query
    "SELECT title, rental_rate FROM film;",

    # 2. Unauthorized table
    "SELECT email FROM customer;",

    # 3. Modification attempt
    "DELETE FROM rental;",

    # 4. Multiple statements
    "SELECT title FROM film; DELETE FROM rental;"
]


# Run each query through the validator
for sql in test_queries:

    result = validator.validate(sql)

    print("=" * 60)
    print("SQL:", sql)
    print("Allowed:", result.allowed)
    print("Reason:", result.reason)

print("=" * 60)
