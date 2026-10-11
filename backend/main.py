# API endpoints, request validation, orchestration, responses

import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

app = FastAPI()


# Define the information we expect from the UI
class QueryRequest(BaseModel):
    question: str


# Check that the backend is running
@app.get("/api/health")
def health():
    return {"status": "running"}


# Receive a question from frontend
@app.post("/api/query")
def process_query(request: QueryRequest):

    print(f"Received from UI: {request.question}")

    return {
        "status": "success",
        "response": f"Backend received: {request.question}"
    }


# TEMPORARY: Serve UI through FastAPI.
# Keep this LAST so it does not intercept /api routes.
app.mount(
    "/",
    StaticFiles(directory="./UI", html=True),
    name="static"
)


# Only needed when running python main.py directly
if __name__ == "__main__":
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8000
    )
