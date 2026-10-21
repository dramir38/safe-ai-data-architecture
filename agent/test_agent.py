import os
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from langchain_ollama import OllamaLLM
from langchain_core.prompts import ChatPromptTemplate

# Initialize the FastAPI app for the AI Agent microservice
app = FastAPI(title="AI Agent Service")

# ---------------------------------------------------------------------------
# 1. LLM CONFIGURATION & CONNECTION
# ---------------------------------------------------------------------------
# Connects LangChain to your local Ollama instance using the environment variable
# or falls back to localhost if not specified.
ollama_host = os.getenv("OLLAMA_HOST", "http://localhost:11434")
llm = OllamaLLM(model="qwen2.5-coder:1.5b", base_url=ollama_host)


# ---------------------------------------------------------------------------
# 2. SQL GENERATION SETUP
# ---------------------------------------------------------------------------
# Clean summary of the Pagila database schema so the model knows valid tables and columns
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
"""

# Define system instructions telling the LLM to output pure PostgreSQL query code using the schema.
sql_prompt = ChatPromptTemplate.from_messages([
    ("system", f"""You are an expert SQL assistant. Convert the user's request into a valid PostgreSQL query based STRICTLY on the following database schema:

{pagila_schema}

Return ONLY the raw SQL code without formatting or markdown."""),
    ("user", "{question}")
])
sql_chain = sql_prompt | llm


def generate_sql(question: str) -> str:
    """
    Takes a natural language question from the user, invokes the LLM chain,
    cleans any markdown code fences, and returns raw executable PostgreSQL.
    """
    response = sql_chain.invoke({"question": question}).strip()

    # Strip Markdown code blocks if the model includes them (e.g., ```sql ... ```)
    generated_sql = response
    if generated_sql.startswith("```"):
        lines = generated_sql.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        generated_sql = "\n".join(lines).strip()

    return generated_sql


# ---------------------------------------------------------------------------
# 3. RESULT EXPLANATION SETUP
# ---------------------------------------------------------------------------
def explain_results(question: str, columns: list, rows: list) -> str:
    """
    Takes the original user question and the approved database results (columns & rows),
    then uses the LLM to write a friendly natural-language explanation.
    """
    explanation_prompt = ChatPromptTemplate.from_messages([
        ("system", "You are a helpful data assistant. Given the user's original question, the resulting database columns, and rows, provide a clear and concise natural language answer."),
        ("user", "Question: {question}\n\nColumns: {columns}\n\nRows: {rows}")
    ])
    explanation_chain = explanation_prompt | llm

    explanation = explanation_chain.invoke({
        "question": question,
        "columns": str(columns),
        "rows": str(rows)
    }).strip()

    return explanation


# ---------------------------------------------------------------------------
# 4. PYDANTIC REQUEST SCHEMAS (Data Validation for API Endpoints)
# ---------------------------------------------------------------------------
class SQLRequest(BaseModel):
    question: str

class ExplainRequest(BaseModel):
    question: str
    columns: list
    rows: list


# ---------------------------------------------------------------------------
# 5. FASTAPI ENDPOINTS (Exposed to the Backend Container)
# ---------------------------------------------------------------------------
@app.post("/generate-sql")
def api_generate_sql(request: SQLRequest):
    """
    Endpoint called by backend/ai.py to translate a natural language query into SQL.
    """
    try:
        sql = generate_sql(request.question)
        return {"sql": sql}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/explain-results")
def api_explain_results(request: ExplainRequest):
    """
    Endpoint called by backend/ai.py to translate raw SQL results into a plain text answer.
    """
    try:
        explanation = explain_results(request.question, request.columns, request.rows)
        return {"explanation": explanation}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ---------------------------------------------------------------------------
# 6. SERVER STARTUP BLOCK
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import uvicorn
    # Runs the AI agent service locally on port 8000
    uvicorn.run(app, host="127.0.0.1", port=8000)