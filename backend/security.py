# Handles communication between the backend and the security proxy.
# SQL validation and database execution are performed by the proxy.

import os
import requests


# Retrieve the security proxy URL from the environment.
# Default to localhost when running outside Docker.
SECURITY_PROXY_URL = os.getenv(
    "SECURITY_PROXY_URL",
    "http://127.0.0.1:8002"
)


# Submit generated SQL and the authenticated user's role to the
# security proxy for validation and execution.
def validate_and_execute_sql(sql: str, role: str) -> dict:
    url = f"{SECURITY_PROXY_URL}/validate-and-execute"

    # Retrieve the API key used for service-to-service authentication.
    # Prevent requests from being sent without a configured credential.
    api_key = os.getenv("SECURITY_PROXY_API_KEY")
    if not api_key:
        raise RuntimeError(
            "SECURITY_PROXY_API_KEY environment variable is not configured"
        )

    # Provide the generated SQL and user role so the security proxy
    # can enforce the appropriate data access restrictions.
    payload = {
        "sql": sql,
        "role": role
    }

    # Authenticate the backend's request to the security proxy.
    headers = {
        "X-Proxy-API-Key": api_key
    }

    try:

        # Submit the request with a timeout to prevent indefinite
        # connection or response waits.
        response = requests.post(
            url,
            json=payload,
            headers=headers,
            timeout=30
        )

        # Treat HTTP 400 responses as rejected queries rather than
        # service failures. Return a structured denial to the backend.
        if response.status_code == 400:
            data = response.json()
            return {
                "allowed": False,
                "reason": data.get(
                    "detail",
                    "Query blocked by security proxy."
                ),
                "tables": [],
                "columns": [],
                "rows": []
            }

        # Raise an exception for other unsuccessful HTTP responses.
        response.raise_for_status()

        # Return the security proxy's response to the backend
        # for further processing.
        return response.json()

    # Convert communication failures into a consistent exception
    # that the centralized backend can handle and record.
    except requests.exceptions.RequestException as e:
        raise RuntimeError(
            f"Failed to communicate with Security Proxy service: {e}"
        ) from e