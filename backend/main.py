# API endpoints, request validation, orchestration, responses
import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

app = FastAPI()

# Setting html=True targets index.html automatically at the root path
app.mount("/", StaticFiles(directory="./UI", html=True), name="static")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
