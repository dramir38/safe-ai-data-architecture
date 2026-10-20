
from fastapi import FastAPI
from pydantic import BaseModel

from Proxy.security_proxy import SecurityProxy

app = FastAPI(title="Security Proxy Service")


class SQLRequest(BaseModel):
    sql: str


@app.post("/validate-and-execute")
def validate_and_execute(request: SQLRequest):
    proxy = SecurityProxy()
    result = proxy.execute(request.sql)

    if not result["allowed"]:
        return {
            "status": "blocked",
            "allowed": False,
            "reason": result["reason"],
            "columns": [],
            "rows": []
        }

    return {
        "status": "allowed",
        **result
    }

