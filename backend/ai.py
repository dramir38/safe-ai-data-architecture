import os
import requests

# Get the AI Agent service URL from environment variables, defaulting to local port 8000
AI_AGENT_URL = os.getenv("AI_AGENT_URL", "http://127.0.0.1:8000")


def generate_sql(question: str) -> str:
    """
    Sends the user's natural language question to the AI Agent service (port 8000)
    and returns the generated SQL query string.
    """
    url = f"{AI_AGENT_URL}/generate-sql"
    payload = {"question": question}

    try:
        response = requests.post(url, json=payload, timeout=30)
        response.raise_for_status()
        data = response.json()
        return data.get("sql", "")
    except requests.exceptions.RequestException as e:
        raise RuntimeError(f"Failed to communicate with AI Agent for SQL generation: {e}")


def explain_results(question: str, columns: list, rows: list) -> str:
    """
    Sends the original question along with approved database columns and rows 
    to the AI Agent service to generate a natural-language explanation.
    """
    url = f"{AI_AGENT_URL}/explain-results"
    payload = {
        "question": question,
        "columns": columns,
        "rows": rows
    }

    try:
        response = requests.post(url, json=payload, timeout=30)
        response.raise_for_status()
        data = response.json()
        return data.get("explanation", "")
    except requests.exceptions.RequestException as e:
        raise RuntimeError(f"Failed to communicate with AI Agent for result explanation: {e}")