# Handles communication between the backend and the AI agent.
# Supports SQL generation, result explanation, conversation context,
# and clarification resolution.

import os
import requests


# Retrieve the AI agent service URL from the environment.
# Default to localhost when running outside Docker.
AI_AGENT_URL = os.getenv("AI_AGENT_URL", "http://127.0.0.1:8000")


# Submit a natural-language question to the AI agent for SQL generation.
def generate_sql(question: str) -> str:
    """
    Send a natural-language question to the AI agent
    and return the generated SQL query.
    """
    url = f"{AI_AGENT_URL}/generate-sql"
    payload = {"question": question}

    try:

        # Submit the question and check for HTTP errors.
        response = requests.post(url, json=payload, timeout=30)
        response.raise_for_status()

        # Extract the generated SQL from the response.
        # SQL returned by the AI agent still requires security validation.
        data = response.json()
        return data.get("sql", "")

    # Convert communication failures into a consistent backend exception.
    except requests.exceptions.RequestException as e:
        raise RuntimeError(f"Failed to communicate with AI Agent for SQL generation: {e}")


# Request a natural-language explanation of approved database results.
def explain_results(question: str, columns: list, rows: list, sql: str | None = None) -> str:
    """
    Send the user's question and approved database results
    to the AI agent for a natural-language explanation.
    """
    url = f"{AI_AGENT_URL}/explain-results"

    # Provide the question, result columns, returned rows, and optional SQL
    # so the agent can explain the results in the appropriate context.
    payload = {
        "question": question,
        "columns": columns,
        "rows": rows,
        "sql": sql,
    }

    try:

        # Allow additional processing time for AI-generated explanations.
        response = requests.post(url, json=payload, timeout=120)
        response.raise_for_status()

        # Extract the natural-language explanation from the response.
        data = response.json()
        return data.get("explanation", "")

    except requests.exceptions.RequestException as e:
        raise RuntimeError(f"Failed to communicate with AI Agent for result explanation: {e}")


# Process a question using the unified AI workflow.
def process_question(question: str, history: list[dict] | None = None) -> dict:
    """
    Send the user's question and optional conversation history
    to the AI agent.

    The agent determines whether it can generate SQL,
    requires clarification, or cannot process the question.
    """
    url = f"{AI_AGENT_URL}/process-question"

    # Include conversation history supplied by the centralized backend.
    # Use an empty list when no previous conversation context is available.
    payload = {
        "question": question,
        "history": history or [],
    }

    try:

        # Submit the question and conversation context to the AI agent.
        response = requests.post(
            url,
            json=payload,
            timeout=120
        )

        response.raise_for_status()
        data = response.json()

        # Verify that the response is a dictionary before returning it.
        # The centralized backend handles individual response statuses
        # and validates the presence of generated SQL.
        if not isinstance(data, dict):
            raise ValueError("Invalid AI response format.")

        return data

    # Handle communication failures and invalid response formats.
    except (
            requests.exceptions.RequestException,
            ValueError
    ) as e:
        raise RuntimeError(
            f"Failed to process AI question: {e}"
        ) from e


# Reconstruct a complete question after the user provides clarification.
def resolve_question(
        original_question: str,
        clarification_question: str,
        user_answer: str
) -> str:
    """
    Send the original question, AI clarification question,
    and user's answer to the AI agent.

    Return a complete, standalone question that can be
    passed back into process_question().
    """
    url = f"{AI_AGENT_URL}/resolve-question"

    # Provide the complete clarification exchange so the AI agent
    # can reconstruct the user's intended question.
    payload = {
        "original_question": original_question,
        "clarification_question": clarification_question,
        "user_answer": user_answer
    }

    try:

        # Submit the clarification context to the AI agent.
        response = requests.post(
            url,
            json=payload,
            timeout=120
        )

        response.raise_for_status()
        data = response.json()

        # Verify that the AI agent returned the expected response structure.
        if not isinstance(data, dict):
            raise ValueError("Invalid resolution response.")

        resolved_question = data.get("resolved_question")

        # Reject missing, empty, or incorrectly formatted questions.
        if (
                not isinstance(resolved_question, str)
                or not resolved_question.strip()
        ):
            raise ValueError("AI returned an empty resolved question.")

        # Remove unnecessary whitespace before returning the question.
        return resolved_question.strip()

    # Convert communication and response validation failures
    # into a consistent exception for the centralized backend.
    except (
            requests.exceptions.RequestException,
            ValueError
    ) as e:
        raise RuntimeError(
            f"Failed to resolve question: {e}"
        ) from e