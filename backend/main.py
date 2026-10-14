# API endpoints, request validation, orchestration, responses
import uvicorn
from fastapi import FastAPI, HTTPException, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from users import generate_password, change_password, verify_user, get_password_hash, get_user_role, change_user_role, add_user
from auth import password_match, hash_password, verify_password
from ai import generate_sql, explain_results
from security import validate_and_execute_sql
from sessions import create_session, get_session, revoke_session, cleanup_expired_sessions

app = FastAPI()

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

# Check that the backend is running
@app.get("/api/health")
def health():
    return {"status": "running"}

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

# Receive a question from frontend
@app.post("/api/query")
def process_query(request: QueryRequest):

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
def user_change_password(request: ChangePasswordRequest):

    if not password_match(request.new_password, request.confirm_password):
        raise HTTPException(status_code=400, detail="New passwords do not match.")

    stored_hash = get_password_hash(username)

    if not stored_hash or not verify_password(request.old_password, stored_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials.")

    change_password(request.username, request.old_password, hash_password(request.new_password))

    return {
        "status": "success",
        "response": "Password changed successfully."
    }


# ADMIN ONLY CONTROLS
# Add user to database
@app.post("/api/add_user")
def admin_new_user(request: NewUserRequest):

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
def admin_change_user_role(request: ChangeRoleRequest):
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
        port=8002
    )