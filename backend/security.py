import os
import requests


SECURITY_PROXY_URL = os.getenv(
    "SECURITY_PROXY_URL",
    "http://127.0.0.1:8002"
)


def validate_and_execute_sql(sql: str, role: str) -> dict:
    url = f"{SECURITY_PROXY_URL}/validate-and-execute"

    api_key = os.getenv("SECURITY_PROXY_API_KEY")
    if not api_key:
        raise RuntimeError(
            "SECURITY_PROXY_API_KEY environment variable is not configured"
        )

    payload = {
        "sql": sql,
        "role": role
    }

    headers = {
        "X-Proxy-API-Key": api_key
    }

    try:
        response = requests.post(
            url,
            json=payload,
            headers=headers,
            timeout=30
        )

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

        response.raise_for_status()
        return response.json()

    except requests.exceptions.RequestException as e:
        raise RuntimeError(
            f"Failed to communicate with Security Proxy service: {e}"
        ) from e
