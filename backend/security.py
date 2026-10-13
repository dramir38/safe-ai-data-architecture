import os
import requests

# Get the Security Proxy service URL from environment variables, defaulting to port 8002
SECURITY_PROXY_URL = os.getenv("SECURITY_PROXY_URL", "http://127.0.0.1:8002")


def validate_and_execute_sql(sql: str) -> dict:
    """
    Sends the generated SQL query to David's Security Proxy service (port 8002).
    Returns a dictionary containing validation status, reason, tables, columns, 
    and execution results (if approved).
    """
    url = f"{SECURITY_PROXY_URL}/validate-and-execute"
    payload = {"sql": sql}

    try:
        response = requests.post(url, json=payload, timeout=30)

        # If the proxy returns a 400 error (e.g. blocked query), parse the detail message
        if response.status_code == 400:
            data = response.json()
            return {
                "allowed": False,
                "reason": data.get("detail", "Query blocked by security proxy."),
                "tables": [],
                "columns": [],
                "rows": []
            }

        response.raise_for_status()
        return response.json()

    except requests.exceptions.RequestException as e:
        raise RuntimeError(f"Failed to communicate with Security Proxy service: {e}")