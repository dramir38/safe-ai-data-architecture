import json
import logging
import os
import re
from typing import Any, Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from langchain_ollama import OllamaLLM
from langchain_core.messages import SystemMessage
from langchain_core.prompts import ChatPromptTemplate


app = FastAPI(title="AI Agent Service - Clarification Test")
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# 1. OLLAMA CONFIGURATION
# ---------------------------------------------------------------------------
ollama_host = os.getenv("OLLAMA_HOST", "http://localhost:11434")
llm = OllamaLLM(
    model="qwen2.5-coder:1.5b",
    base_url=ollama_host,
    temperature=0,
)

# ---------------------------------------------------------------------------
# 2. APPROVED PAGILA SCHEMA CONTEXT
# ---------------------------------------------------------------------------
pagila_schema = """
POSTGRESQL SCHEMA (Pagila Database):
1. actor (actor_id, first_name, last_name, last_update)
2. address (address_id, address, address2, district, city_id, postal_code, phone, last_update)
3. category (category_id, name, last_update)
4. city (city_id, city, country_id, last_update)
5. country (country_id, country, last_update)
6. customer (customer_id, store_id, first_name, last_name, email, address_id, activebool, create_date, last_update, active)
7. film (film_id, title, description, release_year, language_id, rental_duration, rental_rate, length, replacement_cost, rating, last_update, special_features, fulltext)
8. film_actor (actor_id, film_id, last_update)
9. film_category (film_id, category_id, last_update)
10. inventory (inventory_id, film_id, store_id, last_update)
11. language (language_id, name, last_update)
12. payment (payment_id, customer_id, staff_id, rental_id, amount, payment_date)
13. rental (rental_id, rental_date, inventory_id, customer_id, return_date, staff_id, last_update)
14. staff (staff_id, first_name, last_name, address_id, picture, email, store_id, active, username, password, last_update)
15. store (store_id, manager_staff_id, address_id, last_update)

KNOWN RELATIONSHIPS:
- film.film_id = inventory.film_id
- inventory.inventory_id = rental.inventory_id
- rental.rental_id = payment.rental_id
- film.film_id = film_category.film_id
- category.category_id = film_category.category_id
- film.film_id = film_actor.film_id
- actor.actor_id = film_actor.actor_id
- rental.customer_id = customer.customer_id
- payment.customer_id = customer.customer_id

IMPORTANT FIELD MEANINGS:
- film.rating is a CONTENT CLASSIFICATION: G, PG, PG-13, R, or NC-17.
- film.rating is NOT a review score, audience rating, or quality ranking.
- The listed schema has no audience review-score field.
- Film popularity can be measured by counting rentals, if requested.
- Film rental revenue can be measured using payment amounts and rental records.
"""


# ---------------------------------------------------------------------------
# 3. SQL GENERATION
# ---------------------------------------------------------------------------
sql_system_message = (
    "You generate read-only PostgreSQL SELECT queries using ONLY the following schema.\n"
    + pagila_schema
    + "\nRULES:\n"
    "- Never invent tables, columns, joins, or ranking criteria.\n"
    "- Select only the needed columns; avoid SELECT *.\n"
    "- Do not confuse film.rating (content classification) with review scores.\n"
    "- If the information is unavailable, return exactly CANNOT_ANSWER.\n"
    "- Return ONLY raw SQL (or CANNOT_ANSWER). No Markdown or explanations.\n"
)

# SystemMessage is literal text, so examples or schema braces in it are NOT
# interpreted as LangChain template variables. Only {question} is a variable.
sql_prompt = ChatPromptTemplate.from_messages([
    SystemMessage(content=sql_system_message),
    ("human", "{question}"),
])
sql_chain = sql_prompt | llm


class SQLGenerationError(Exception):
    """Raised when the model fails to produce a usable SQL-only response."""


def generate_sql(question: str) -> str:
    response = sql_chain.invoke({"question": question}).strip()

    if response.upper() == "CANNOT_ANSWER":
        raise SQLGenerationError("The requested information is not in the available schema.")

    # Accept a single fenced SQL block, but do not silently extract SQL from
    # a long explanation. This prevents prose from reaching the security proxy.
    fenced = re.fullmatch(r"```(?:sql)?\s*([\s\S]*?)\s*```", response, re.IGNORECASE)
    if fenced:
        response = fenced.group(1).strip()

    if not re.match(r"^(SELECT|WITH)\b", response, re.IGNORECASE):
        raise SQLGenerationError("The model did not return SQL-only output.")

    # This is a format check, NOT SQL authorization or full SQL validation.
    # The security proxy must still parse and authorize the statement.
    return response

# ---------------------------------------------------------------------------
# 4. QUESTION CLARIFICATION
# ---------------------------------------------------------------------------
clarification_system_message = (
    "You decide if a user's question can be answered unambiguously from this database.\n"
    + pagila_schema
    + "\nRULES:\n"
    "- Do not generate SQL. Do not rewrite the user's question.\n"
    "- If the question is clear and the schema supports it, needs_clarification is false.\n"
    "- If the question is ambiguous, needs_clarification is true.\n"
    "- If a ranking is requested but the ranking measure is missing, ask what measure to use.\n"
    "- 'Top rated films' is ambiguous: film.rating is a CONTENT classification, not reviews.\n"
    "- Never treat G, PG, PG-13, R, NC-17 as film-quality scores or genres.\n"
    "- If data is unavailable, explain the limitation in a clarification question.\n"
    "- Return exactly one JSON object with keys needs_clarification (boolean) and question (string).\n"
    "- If no clarification is needed, question must be an empty string.\n"
    "- Return JSON ONLY: no Markdown, no other text.\n\n"
    'EXAMPLE 1\nUser: Show me the ten longest films\n'
    'Output: {"needs_clarification": false, "question": ""}\n\n'
    'EXAMPLE 2\nUser: Show me the top 10 rated films\n'
    'Output: {"needs_clarification": true, "question": "Do you mean most rented films, highest rental revenue, or a specific content classification? This database has no audience review scores."}\n\n'
    'EXAMPLE 3\nUser: Show me the ten most rented films\n'
    'Output: {"needs_clarification": false, "question": ""}\n\n'
    'EXAMPLE 4\nUser: Show me the best customers\n'
    'Output: {"needs_clarification": true, "question": "Should I rank customers by total spending or number of rentals?"}\n'
)

# Passing the system message as SystemMessage prevents the JSON examples above
# from triggering LangChain's missing-template-variable error.
clarification_prompt = ChatPromptTemplate.from_messages([
    SystemMessage(content=clarification_system_message),
    ("human", "{question}"),
])
clarification_chain = clarification_prompt | llm

def _known_ambiguous_question(question: str) -> Optional[str]:
    """Reliable fallbacks for ambiguous requests found during testing."""
    q = " ".join(question.lower().split())
    number = r"(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten)"

    if re.search(rf"\b(?:top|highest|best)\s+(?:{number}\s+)?(?:best\s+)?rated\b", q):
        return (
            "Do you mean most rented films, films with the highest rental revenue, "
            "or films with a particular content rating? "
            "This database does not contain audience review scores."
        )

    if re.search(rf"\btop\s+{number}\s+(?:films|movies|customers)\s*[?.!]*$",q):
        return "What should I use to rank them (for example, rental count or total spending)?"

    if re.search(r"\bbest\s+customers\b", q):
        return "Should I rank customers by total spending or by number of rentals?"

    return None


def _parse_clarification_json(raw: str) -> dict:
    """Accept a JSON object (optionally surrounded by a code fence)."""
    text = raw.strip()
    fenced = re.fullmatch(r"```(?:json)?\s*([\s\S]*?)\s*```", text, re.IGNORECASE)
    if fenced:
        text = fenced.group(1).strip()

    # Some small models add a sentence around otherwise usable JSON.
    if not text.startswith("{"):
        match = re.search(r"\{[\s\S]*?\}", text)
        if match:
            text = match.group(0)

    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("Clarification output must be a JSON object.")
    if type(data.get("needs_clarification")) is not bool:
        raise ValueError("needs_clarification must be a JSON boolean.")
    if not isinstance(data.get("question"), str):
        raise ValueError("question must be a JSON string.")
    if data["needs_clarification"] and not data["question"].strip():
        raise ValueError("A clarification question is required when ambiguous.")

    return {
        "needs_clarification": data["needs_clarification"],
        "question": data["question"].strip() if data["needs_clarification"] else "",
    }


def clarify_question(question: str) -> dict:
    """Check ambiguity; fail closed instead of approving a malformed answer."""
    known_issue = _known_ambiguous_question(question)
    if known_issue is not None:
        return {"needs_clarification": True, "question": known_issue}

    raw = clarification_chain.invoke({"question": question})
    try:
        return _parse_clarification_json(raw)
    except (ValueError, json.JSONDecodeError) as exc:
        logger.warning("Could not parse clarification response: %s; output=%r", exc, raw)
        return {
            "needs_clarification": True,
            "question": "Could you specify exactly which records and ranking or filter you want?",
        }


def process_question(question: str) -> dict:
    """Clarify first, generate SQL only for clear requests."""
    decision = clarify_question(question)
    if decision["needs_clarification"]:
        return {
            "status": "clarification_needed",
            "sql": None,
            "response": decision["question"],
        }

    try:
        sql = generate_sql(question)
    except SQLGenerationError as exc:
        return {"status": "generation_failed", "sql": None, "response": str(exc)}

    return {"status": "success", "sql": sql, "response": None}

# ---------------------------------------------------------------------------
# 5. RESOLVE A CLARIFICATION ANSWER INTO ONE COMPLETE QUESTION
# ---------------------------------------------------------------------------
resolution_system_message = (
    "You rewrite a user's database question using their answer to a clarification. "
    "You do not answer the question and you do not generate SQL.\n"
    "Use these three pieces of information: the ORIGINAL question, the "
    "CLARIFICATION asked, and the USER'S answer.\n"
    "Return only ONE complete standalone natural-language question.\n"
    "Preserve the original number of records, subject, filters, and date range.\n"
    "Use the user's answer to resolve the missing ranking or filter.\n"
    "Do not invent any details the user did not provide.\n"
    "If the reply is clearly an entirely new request, return that new request.\n"
    "Do not include SQL, Markdown, labels, quotation marks, or an explanation.\n"
    "EXAMPLE 1\n"
    "Original: Show me the top ten rated films\n"
    "Clarification: Do you mean most rented films, highest rental revenue, or content rating?\n"
    "Answer: Most rented films\n"
    "Output: Show me the ten most rented films.\n\n"
    "EXAMPLE 2\n"
    "Original: Show me the best customers\n"
    "Clarification: Should I rank customers by spending or number of rentals?\n"
    "Answer: By total spending\n"
    "Output: Show me the customers ranked by total spending.\n"
)

resolution_prompt = ChatPromptTemplate.from_messages([
    # Literal SystemMessage avoids LangChain treating example text as variables.
    SystemMessage(content=resolution_system_message),
    ("human", "Original: {original_question}\nClarification: {clarification_question}\nAnswer: {user_answer}"),
])
resolution_chain = resolution_prompt | llm


def resolve_question(original_question: str, clarification_question: str, user_answer: str) -> str:
    """Turn a short clarification reply into a standalone question for process_question()."""
    if not all(isinstance(value, str) and value.strip() for value in (
        original_question, clarification_question, user_answer
    )):
        raise ValueError("Original question, clarification, and answer must be nonempty strings.")

    resolved = resolution_chain.invoke({
        "original_question": original_question.strip(),
        "clarification_question": clarification_question.strip(),
        "user_answer": user_answer.strip(),
    }).strip()

    # Accept minor harmless prefacing, but reject unexpected formats.
    resolved = re.sub(r"^resolved (?:question|request):\s*", "", resolved, flags=re.IGNORECASE)
    resolved = resolved.strip().strip('"').strip("'").strip()
    if (not resolved or len(resolved) > 500 or "\n" in resolved or
            resolved.startswith("```") or
            re.match(r"^(SELECT|WITH|INSERT|UPDATE|DELETE|DROP|ALTER)\b", resolved, re.IGNORECASE)):
        raise ValueError("AI returned an invalid resolved question.")

    return resolved

# ---------------------------------------------------------------------------
# 6. RESULT EXPLANATION
# ---------------------------------------------------------------------------
explanation_prompt = ChatPromptTemplate.from_messages([
    SystemMessage(content=(
        "Explain database query results clearly and accurately. "
        "Use only the supplied SQL and result rows. "
        "Never invent rankings, order, reviews, or popularity claims. "
        "If SQL is not supplied, do not infer how rows were sorted. "
        "The film.rating field contains content classifications, not review scores. "
        "Keep the explanation short."
    )),
    ("human", "Question: {question}\nSQL: {sql}\nColumns: {columns}\nRows: {rows}"),
])
explanation_chain = explanation_prompt | llm


def explain_results(question: str, columns: list, rows: list, sql: Optional[str] = None) -> str:
    return explanation_chain.invoke({
        "question": question,
        "sql": sql or "Not supplied",
        "columns": json.dumps(columns, default=str),
        "rows": json.dumps(rows, default=str),
    }).strip()

# ---------------------------------------------------------------------------
# 7. FASTAPI REQUEST MODELS
# ---------------------------------------------------------------------------
class SQLRequest(BaseModel):
    question: str


class ResolveRequest(BaseModel):
    original_question: str
    clarification_question: str
    user_answer: str


class ExplainRequest(BaseModel):
    question: str
    columns: list
    rows: list
    sql: Optional[str] = None  # Optional: maintains compatibility with older tests.


# ---------------------------------------------------------------------------
# 8. FASTAPI ENDPOINTS
# ---------------------------------------------------------------------------
@app.post("/clarify-question")
def api_clarify_question(request: SQLRequest):
    try:
        return clarify_question(request.question)
    except Exception as exc:
        logger.exception("Clarification service error")
        raise HTTPException(status_code=502, detail="AI clarification service failed.") from exc


@app.post("/process-question")
def api_process_question(request: SQLRequest):
    try:
        return process_question(request.question)
    except Exception as exc:
        logger.exception("Question processing error")
        raise HTTPException(status_code=502, detail="AI question processing failed.") from exc


@app.post("/resolve-question")
def api_resolve_question(request: ResolveRequest):
    """Test clarification rewriting independently; this endpoint does not generate SQL."""
    try:
        resolved = resolve_question(
            request.original_question,
            request.clarification_question,
            request.user_answer,
        )
        return {"resolved_question": resolved}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Clarification resolution error")
        raise HTTPException(status_code=502, detail="AI question resolution failed.") from exc


@app.post("/generate-sql")
def api_generate_sql(request: SQLRequest):
    try:
        return {"sql": generate_sql(request.question)}
    except SQLGenerationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("SQL generation service error")
        raise HTTPException(status_code=502, detail="AI SQL generation service failed.") from exc


@app.post("/explain-results")
def api_explain_results(request: ExplainRequest):
    try:
        explanation = explain_results(request.question, request.columns, request.rows, request.sql)
        return {"explanation": explanation}
    except Exception as exc:
        logger.exception("Result explanation service error")
        raise HTTPException(status_code=502, detail="AI explanation service failed.") from exc


# ---------------------------------------------------------------------------
# 9. STARTUP
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)