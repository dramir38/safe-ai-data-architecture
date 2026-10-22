from Proxy.security_proxy import SecurityProxy
from Proxy.sql_validator import SQLValidator
from unittest.mock import Mock


def test_approved_query_reaches_executor():
    proxy = SecurityProxy.__new__(SecurityProxy)

    proxy.validator = SQLValidator()
    proxy.executor = Mock()

    sql = "SELECT film_id, title FROM film LIMIT 5"

    proxy.executor.execute_query.return_value = {
        "rows": [(1, "ACADEMY DINOSAUR")],
        "row_count": 1,
        "truncated": False
    }

    result = proxy.execute(sql)

    assert result["allowed"] is True
    assert result["row_count"] == 1

    # Verify the exact approved SQL was forwarded.
    proxy.executor.execute_query.assert_called_once_with(sql)

    print("PASS: Approved SQL reached the executor.")


def test_rejected_query_never_reaches_executor():
    # Construct the proxy without opening a database connection.
    proxy = SecurityProxy.__new__(SecurityProxy)

    proxy.validator = SQLValidator()
    proxy.executor = Mock()

    # This column is restricted by our security policy.
    sql = "SELECT last_update FROM film"

    result = proxy.execute(sql)

    # Verify the proxy rejected the query.
    assert result["allowed"] is False
    assert result["rows"] == []

    # Most importantly, verify SQL execution was never attempted.
    proxy.executor.execute_query.assert_not_called()

    print("PASS: Rejected SQL never reached the executor.")


if __name__ == "__main__":
    test_rejected_query_never_reaches_executor()
    test_approved_query_reaches_executor()
