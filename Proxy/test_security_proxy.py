
from unittest.mock import Mock, patch

from Proxy.security_proxy import SecurityProxy


def make_proxy():
    """Create a proxy without opening a database connection."""
    return SecurityProxy()


def test_approved_query_reaches_executor():
    proxy = make_proxy()
    sql = "SELECT film_id, title FROM film LIMIT 5"

    with patch("Proxy.security_proxy.DatabaseExecutor") as mock_executor_class:
        mock_executor = mock_executor_class.return_value
        mock_executor.execute_query.return_value = {
            "columns": ["film_id", "title"],
            "rows": [(1, "ACADEMY DINOSAUR")],
            "row_count": 1,
            "truncated": False,
        }

        result = proxy.execute(sql, role="user")

        assert result["allowed"] is True
        assert result["row_count"] == 1

        mock_executor_class.assert_called_once_with(role="user")
        mock_executor.execute_query.assert_called_once_with(sql)

    print("PASS: Approved SQL reached the executor.")


def test_rejected_query_never_reaches_executor():
    proxy = make_proxy()
    sql = "SELECT last_update FROM film"

    with patch("Proxy.security_proxy.DatabaseExecutor") as mock_executor_class:
        result = proxy.execute(sql, role="user")

        assert result["allowed"] is False
        assert result["rows"] == []

        mock_executor_class.assert_not_called()

    print("PASS: Rejected SQL never reached the executor.")


def test_invalid_roles_are_rejected():
    proxy = make_proxy()
    sql = "SELECT film_id FROM film"

    invalid_roles = [
        "guest",
        "superadmin",
        "USER",
        "",
        None,
    ]

    with patch("Proxy.security_proxy.DatabaseExecutor") as mock_executor_class:
        for role in invalid_roles:
            result = proxy.execute(sql, role=role)

            assert result["allowed"] is False
            assert result["reason"] == "Invalid or unauthorized role"

        mock_executor_class.assert_not_called()

    print("PASS: Invalid roles were rejected.")


def test_valid_roles_reach_correct_executor():
    proxy = make_proxy()
    sql = "SELECT film_id FROM film LIMIT 5"

    for role in ["user", "manager", "admin"]:
        with patch("Proxy.security_proxy.DatabaseExecutor") as mock_executor_class:
            mock_executor = mock_executor_class.return_value
            mock_executor.execute_query.return_value = {
                "columns": ["film_id"],
                "rows": [(1,)],
                "row_count": 1,
                "truncated": False,
            }

            result = proxy.execute(sql, role=role)

            assert result["allowed"] is True
            mock_executor_class.assert_called_once_with(role=role)
            mock_executor.execute_query.assert_called_once_with(sql)

    print("PASS: All authorized roles reached their assigned executor.")


if __name__ == "__main__":
    test_approved_query_reaches_executor()
    test_rejected_query_never_reaches_executor()
    test_invalid_roles_are_rejected()
    test_valid_roles_reach_correct_executor()

    print("\n4/4 security proxy tests passed.")
