import os
import secrets

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, ConfigDict

from Proxy.security_proxy import SecurityProxy


app = FastAPI(title="Security Proxy Service")


class SQLRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sql: str
    role: str


def verify_backend(api_key: str | None) -> None:
    expected_key = os.getenv("SECURITY_PROXY_API_KEY")

    # Fail closed if the shared secret is not configured.
    if not expected_key:
        raise HTTPException(
            status_code=503,
            detail="Security Proxy authentication is not configured"
        )

    if not api_key or not secrets.compare_digest(
            api_key, expected_key
    ):
        raise HTTPException(
            status_code=401,
            detail="Unauthorized service request"
        )


@app.post("/validate-and-execute")
def validate_and_execute(
        request: SQLRequest,
        x_proxy_api_key: str | None = Header(default=None)
):
    # Authenticate the calling backend before processing SQL.
    verify_backend(x_proxy_api_key)

    proxy = SecurityProxy()
    result = proxy.execute(request.sql, role=request.role)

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
