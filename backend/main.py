# API endpoints, request validation, orchestration, responses
import uvicorn
from fastapi import FastAPI, HTTPException, Response, Cookie, Depends
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from users import generate_password, change_password, get_user, verify_user, get_password_hash, get_user_role, change_user_role, add_user
from auth import password_match, hash_password, verify_password
from ai import generate_sql, explain_results
from security import validate_and_execute_sql
from sessions import create_session, get_session, revoke_session, cleanup_expired_sessions

app = FastAPI()

class TokenRequest(BaseModel):
    access_token: str

# Define the information we expect from the frontend
class QueryRequest(BaseModel):
    question: str

# Expected login information from the frontend
class LoginRequest(BaseModel):
    username: str
    password: str

# Expected information to change self password from the frontend
class ChangePasswordRequest(BaseModel):
    old_password: str
    new_password: str
    confirm_password: str

# ADMIN ONLY CONTROLS
# Expected information to change role from the frontend
class ChangeRoleRequest(BaseModel):
    username: str
    role: str

# Expected information for a new user from the frontend
class NewUserRequest(BaseModel):
    username: str
    role: str = "user"


def get_current_user(session: str | None = Cookie(default=None)) -> dict:

    if session is None:
        raise HTTPException(
            status_code=401,
            detail="Authentication required."
        )

    current_user = get_session(session)

    if current_user is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired session."
        )

    role = get_user_role(current_user["username"])

    if role is None:
        raise HTTPException(
            status_code=401,
            detail="User account unavailable."
        )

    return {
        "user_id": current_user["user_id"],
        "username": current_user["username"],
        "role": role
    }

def require_admin(current_user: dict = Depends(get_current_user)) -> dict:

    if current_user["role"] != "admin":
        raise HTTPException(
            status_code=403,
            detail="Administrator access required."
        )

    return current_user



# Check that the backend is running
@app.get("/api/health")
def health():
    return {"status": "running"}

@app.get("/api/me")
def me(current_user: dict = Depends(get_current_user)):

    return {
        "username": current_user["username"],
        "role": current_user["role"]
    }

# Receive login credentials from frontend
@app.post("/api/login")
def login(request: LoginRequest, response: Response):

    # Check whether username exists
    if not verify_user(request.username):
        raise HTTPException(
            status_code=401,
            detail="Invalid username or password."
        )

    # Retrieve stored password hash
    password_hash = get_password_hash(request.username)

    if not password_hash:
        raise HTTPException(
            status_code=401,
            detail="Invalid username or password."
        )

    # Verify password
    if not verify_password(request.password, password_hash):
        raise HTTPException(
            status_code=401,
            detail="Invalid username or password."
        )

    # Create authenticated session
    token = create_session(request.username)

    # Retrieves the user's assigned role
    user_role = get_user_role(request.username)

    # Return sessions cookie to frontend
    response.set_cookie(
        key="session",
        value=token,
        httponly=True,
        secure=False,
        samesite="Lax",
        max_age=1800
    )

    return {
        "authenticated": True,
        "username": request.username,
        "role": user_role
    }

@app.post("/api/logout")
def logout(
    response: Response,
    session: str | None = Cookie(default=None)
):

    # Revoke the session in SQLite
    if session is not None:
        revoke_session(session)

    # Remove the session cookie from the browser
    response.delete_cookie(
        key="session",
        path="/"
    )

    return {
        "status": "success",
        "response": "Logged out successfully."
    }

# Receive a question from frontend
@app.post("/api/query")
def process_query(request: QueryRequest, current_user: dict = Depends(get_current_user)):

    # Step 1: Generate SQL using the AI agent
    sql_request = generate_sql(request.question)

    # Step 2: Send SQL to the security proxy
    # The proxy validates and executes approved queries
    result = validate_and_execute_sql(sql_request)

    # Step 3: Stop if the query is not approved
    if result.get("status") != "allowed":
        return {
            "status": "blocked",
            "response": "Your request was not permitted."
        }

    # Step 4: Ask the AI to explain approved results
    explanation = explain_results(
        request.question,
        result["columns"],
        result["rows"]
    )

    # Step 5: Return everything to the frontend
    return {
        "status": "success",
        "response": explanation,
        "columns": result["columns"],
        "rows": result["rows"]
    }

# Allow user to change their password
@app.post("/api/change_password")
def user_change_password(
    request: ChangePasswordRequest,
    current_user: dict = Depends(get_current_user)
):

    # Get username from the authenticated session
    username = current_user["username"]

    # Verify password confirmation
    if not password_match(request.new_password, request.confirm_password):
        raise HTTPException(
            status_code=400,
            detail="New passwords do not match."
        )

    # Retrieve current password hash
    stored_hash = get_password_hash(username)

    # Verify the user's current password
    if not stored_hash or not verify_password(request.old_password, stored_hash):
        raise HTTPException(
            status_code=401,
            detail="Invalid credentials."
        )

    # Hash and store the new password
    new_hash = hash_password(request.new_password)
    change_password(username, new_hash)

    return {
        "status": "success",
        "response": "Password changed successfully."
    }


# ADMIN ONLY CONTROLS
# Add user to database
@app.post("/api/add_user")
def admin_new_user(request: NewUserRequest, admin: dict = Depends(require_admin)):

    # Generate temporary password
    password = generate_password()

    # Hash the password
    hashed_password = hash_password(password)

    # Save account to database
    add_user(request.username, hashed_password, request.role)

    return {
        "status": "success",
        "response": f"User created successfully. First-time password is {password}"
    }

# Change user role
@app.post("/api/change_user_role")
def admin_change_user_role(request: ChangeRoleRequest, admin: dict = Depends(require_admin)):
    change_user_role(request.username, request.role)
    return {
        "status": "success",
        "response": f"User role changed successfully to {request.role}"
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
        port=8003
    )