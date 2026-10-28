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
        response = requests.post(url, json=payload, timeout=120)
        response.raise_for_status()
        data = response.json()
        return data.get("explanation", "")
    except requests.exceptions.RequestException as e:
        raise RuntimeError(f"Failed to communicate with AI Agent for result explanation: {e}")


def process_question(question: str, conversation_id: str | None = None) -> dict:
    """
    Sends the user's question and optional conversation ID to the AI agent.

    The agent checks whether clarification is needed
    before attempting to generate SQL.
    """

    url = f"{AI_AGENT_URL}/process-question"
    payload = {
        "question": question
    }
    if conversation_id:
        payload["conversation_id"] = conversation_id

    try:
        response = requests.post(
            url,
            json=payload,
            timeout=120
        )

        response.raise_for_status()
        data = response.json()

        if not isinstance(data, dict):
            raise ValueError("Invalid AI response format.")
        return data

    except (
            requests.exceptions.RequestException,
            ValueError
    ) as e:
        raise RuntimeError(
            f"Failed to process AI question: {e}"
        ) from e


def resolve_question(
        original_question: str,
        clarification_question: str,
        user_answer: str
) -> str:
    """
    Sends the original question, AI clarification question,
    and user's answer to the AI agent.

    Returns a complete, standalone question that can be
    passed back into process_question().
    """

    url = f"{AI_AGENT_URL}/resolve-question"
    payload = {
        "original_question": original_question,
        "clarification_question": clarification_question,
        "user_answer": user_answer
    }

    try:
        response = requests.post(
            url,
            json=payload,
            timeout=120
        )

        response.raise_for_status()
        data = response.json()

        # Verify the AI returned the expected structure
        if not isinstance(data, dict):
            raise ValueError("Invalid resolution response.")

        resolved_question = data.get("resolved_question")

        if (
                not isinstance(resolved_question, str)
                or not resolved_question.strip()
        ):
            raise ValueError("AI returned an empty resolved question.")
        return resolved_question.strip()

    except (
            requests.exceptions.RequestException,
            ValueError
    ) as e:
        raise RuntimeError(
            f"Failed to resolve question: {e}"
        ) from e