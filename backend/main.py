# Centralized FastAPI backend for the secure AI reporting system.
# Handles request validation, authentication, authorization, service
# orchestration, conversation management, audit logging, and API responses.
import uvicorn
import sqlite3
import time
import os
import secrets

from fastapi import FastAPI, HTTPException, Response, Cookie, Depends, Query, Header, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from typing import Literal
from contextlib import asynccontextmanager
from datetime import date

from rate_limit import check_rate_limit
from users import (generate_password, change_password, get_user_id, get_must_change_password,
get_password_hash, delete_user, get_user_role, change_user_role, add_user, manager_get_users,
admin_get_users, activate_user, admin_reset_password, get_login_lockout, record_failed_login)
from auth import password_match, hash_password, verify_password
from ai import explain_results, process_question, resolve_question
from security import validate_and_execute_sql
from sessions import (create_session, get_session, revoke_session, revoke_all_user_sessions,
cleanup_expired_sessions, generate_csrf_token, validate_csrf_token, LoginLockedError)
from audit import (
    log_event,
    get_audit_logs,
    count_audit_logs,
    get_audit_log_filter_options,
    get_dashboard_metrics
)
from sqlite_db import DB_PATH, initialize_database
from conversations import (
    create_conversation, list_conversations, rename_conversation, delete_conversation, add_message,
    get_conversation, get_query_context, save_query_context
)


# Initialize the SQLite database and clean up expired sessions at startup.
@asynccontextmanager
async def lifespan(app: FastAPI):

    print("Lifespan startup executed", flush=True)

    # Ensure the application database and required tables exist.
    initialize_database()

    # Remove expired sessions if the database file is available.
    if DB_PATH.is_file():
        print("SQLite found. Running session cleanup.", flush=True)
        cleanup_expired_sessions()
    else:
        print("SQLite not found. Skipping session cleanup.", flush=True)

    yield

app = FastAPI(lifespan=lifespan)

# Request models
# Pydantic validates incoming request bodies before endpoint logic runs.

# Request model for an access token (not currently used by an endpoint below).
class TokenRequest(BaseModel):
    access_token: str

# Describe a conversation turn accepted by the query request model.
class ConversationTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=6000)
    status: str | None = None
    approved_sql: str | None = Field(default=None, max_length=10000)

# Validate incoming questions, optional conversation IDs, and clarification context.
# Accept frontend-supplied history for compatibility with earlier implementations.
# The backend retrieves saved conversation history and approved SQL from SQLite instead.
class QueryRequest(BaseModel):
    question: str = Field(min_length=1, max_length=5000)
    conversation_id: int | None = Field(default=None, ge=1)
    original_question: str | None = None
    clarification_question: str | None = None
    history: list[ConversationTurn] = Field(
        default_factory=list,
        max_length=200
    )

# Accept the credentials required for login.
class LoginRequest(BaseModel):
    username: str
    password: str

# Accept the current password, new password, and password confirmation.
class ChangePasswordRequest(BaseModel):
    old_password: str
    new_password: str
    confirm_password: str

# Validate the requested conversation title. Ownership is enforced by the endpoint and persistence layer.
class RenameConversationRequest(BaseModel):
    title: str = Field(min_length=1, max_length=100)


# Validate saved chat messages and optional AI response metadata.
class ConversationMessageRequest(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=30000)
    ai_status: Literal["success", "clarification_needed", "blocked", "generation_failed", "error"] | None = None
    original_question: str | None = Field(default=None, max_length=5000)
    clarification_question: str | None = Field(default=None, max_length=5000)


# Administrative request models
# Accept a target username and requested account role.
class ChangeRoleRequest(BaseModel):
    username: str
    role: str

# Accept account creation details, defaulting to the standard user role.
class NewUserRequest(BaseModel):
    username: str
    role: str = "user"

# Identify the account to deactivate or reactivate.
class DeleteUserRequest(BaseModel):
    username: str

# Identify the account whose password an administrator wants to reset.
class AdminPasswordResetRequest(BaseModel):
    username: str = Field(min_length=1, max_length=80)

# Replication service request model
# Accept completion metadata reported by the replication job.
class ReplicationCompleteRequest(BaseModel):
    event: str = Field(min_length=1, max_length=100)
    completion: bool
    datetime_completion: str = Field(min_length=1, max_length=30)
    message: str | None = Field(default=None, max_length=500)


# Measure service-call duration and correlate timing output with the audit request ID.
# The finally block records elapsed time even when the service call fails.
def timed_call(stage, request_id, function, *args, **kwargs):
    start = time.perf_counter()

    try:
        return function(*args, **kwargs)

    finally:
        elapsed = time.perf_counter() - start

        print(
            f"[PERF] {request_id} | {stage}: {elapsed:.2f}s",
            flush=True
        )

# Resolve the session cookie to an authenticated user and retrieve current account permissions.
# This dependency also permits users who must change their password before application access.
def get_authenticated_user(session: str | None = Cookie(default=None)) -> dict:

    if session is None:
        raise HTTPException(
            status_code=401,
            detail="Authentication required."
        )

    # Resolve the supplied cookie against server-side session storage.
    current_user = get_session(session)

    if current_user is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired session."
        )

    # Read the current role rather than relying on a role cached by the client.
    role = get_user_role(current_user["username"])

    if role is None:
        raise HTTPException(
            status_code=401,
            detail="User account unavailable."
        )

    return {
        "user_id": current_user["user_id"],
        "username": current_user["username"],
        "role": role,
        "must_change_password": get_must_change_password(
            current_user["username"]
        )
    }

# Require an authenticated user who has completed any mandatory password change.
def get_current_user(
    current_user: dict = Depends(get_authenticated_user)
) -> dict:

    if current_user["must_change_password"]:
        raise HTTPException(
            status_code=403,
            detail="Password change required."
        )

    return current_user

# Validate the session-bound CSRF token supplied in the X-CSRF-Token header.
def require_csrf(
    http_request: Request,
    session: str | None = Cookie(default=None),
    csrf_token: str | None = Header(
        default=None,
        alias="X-CSRF-Token"
    ),
    current_user: dict = Depends(get_authenticated_user)
):

    # Verify that the token belongs to this active session
    if not session or not validate_csrf_token(session, csrf_token):

        # Record the rejected request
        log_event(
            event_type="csrf_validation",
            status="blocked",
            user_id=current_user["user_id"],
            reason=(
                f"Invalid or missing CSRF token for "
                f"{http_request.method} {http_request.url.path}."
            )
        )

        raise HTTPException(
            status_code=403,
            detail="Invalid or missing CSRF token."
        )

    return current_user

# Load the replication service credential from the process environment.
REPLICATION_API_KEY = os.environ.get("REPLICATION_API_KEY")
# Authenticate replication service requests independently of browser user sessions.
# Reject requests when the configured key is missing or does not match.
def require_replication_key(
    replication_key: str | None = Header(
        default=None,
        alias="X-Replication-Key"
    )
):
    # Use a timing-resistant comparison for the supplied service credential.
    if (
        not REPLICATION_API_KEY
        or not replication_key
        or not secrets.compare_digest(replication_key.encode(), REPLICATION_API_KEY.encode())
    ):
        log_event(
            event_type="replication_auth",
            status="blocked",
            user_id=None,
            reason="Invalid or missing replication key."
        )

        raise HTTPException(
            status_code=401,
            detail="Invalid replication credentials."
        )

# Limit AI queries to five requests per minute per authenticated user.
def require_query_rate_limit(
    current_user: dict = Depends(get_current_user)
):

    try:
        retry_after = check_rate_limit(
            user_id=current_user["user_id"],
            endpoint="/api/query",
            limit=5,
            window_seconds=60
        )

    # Fail closed when the rate limiter cannot verify the request.
    except sqlite3.Error:
        raise HTTPException(
            status_code=503,
            detail="Rate limiting service unavailable."
        )

    # Reject requests that exceed the limit and tell the client when to retry.
    if retry_after > 0:

        log_event(
            event_type="api_rate_limit",
            status="blocked",
            user_id=current_user["user_id"],
            reason="AI query rate limit exceeded."
        )

        raise HTTPException(
            status_code=429,
            detail="Too many AI requests. Please try again later.",
            headers={
                "Retry-After": str(retry_after)
            }
        )

    return current_user

# Restrict administrative endpoints to users with the admin role.
def require_admin(current_user: dict = Depends(get_current_user)) -> dict:
    if current_user["role"] != "admin":
        raise HTTPException(
            status_code=403,
            detail="Administrator access is required for this function."
        )

    return current_user

# Allow access to users with either the manager or admin role.
def require_manager(current_user: dict = Depends(get_current_user)) -> dict:
    if current_user["role"] not in ("manager", "admin"):
        raise HTTPException(
            status_code=403,
            detail="Manager or administrator access is required for this function."
        )
    return current_user

# Provide a basic liveness check for the backend process.
@app.get("/api/health")
def health():
    return {"status": "running"}

# Return account information and password-change status for the authenticated session.
@app.get("/api/me")
def me(current_user: dict = Depends(get_authenticated_user)):
    return {
        "username": current_user["username"],
        "role": current_user["role"],
        "must_change_password": current_user["must_change_password"]
    }

# Issue a session-bound CSRF token for subsequent protected requests.
@app.get("/api/csrf-token")
def get_csrf_token(
        response: Response,
        session: str | None = Cookie(default=None),
        current_user: dict = Depends(get_authenticated_user)
):
    # Step 1: Generate a token tied to the current session
    csrf_token = generate_csrf_token(session) if session else None

    if csrf_token is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired session."
        )

    # Step 2: Prevent browsers from caching the token response
    response.headers["Cache-Control"] = "no-store"

    # Step 3: Return the CSRF token to the frontend
    return {
        "csrf_token": csrf_token
    }

# Allow only the local frontend origins to submit login requests.
ALLOWED_LOGIN_ORIGINS = {
    "http://localhost:8003",
    "http://127.0.0.1:8003"
}

# Record and reject login attempts during an active account lockout.
def reject_locked_login(user_id: int | None) -> None:
    log_event(
        event_type="login_lockout",
        status="blocked",
        user_id=user_id,
        reason="Login rejected due to temporary account lockout."
    )

    raise HTTPException(
        status_code=423,
        detail=(
            "Your account has been temporarily locked due to "
            "multiple failed login attempts. "
            "Please try again after the 15-minute lockout period."
        )
    )


# Authenticate an active, unlocked account and issue a browser session cookie.
@app.post("/api/login", status_code=201)
def login(request: LoginRequest, response: Response, http_request: Request):

    # Step 1: Reject login attempts from untrusted origins.
    origin = http_request.headers.get("origin")

    if origin not in ALLOWED_LOGIN_ORIGINS:
        log_event(
            event_type="login_origin_validation",
            status="blocked",
            user_id=None,
            reason="Login request rejected due to untrusted origin."
        )

        raise HTTPException(
            status_code=403,
            detail="Invalid login request origin."
        )

    # Step 2: Retrieve the active user's ID.
    user_id = get_user_id(request.username)

    # Step 3: Check whether the account is temporarily locked.
    lockout = get_login_lockout(request.username)

    if lockout and lockout["locked"]:
        reject_locked_login(user_id)

    # Step 4: Retrieve the password hash for an active account.
    password_hash = (
        get_password_hash(request.username)
        if user_id is not None
        else None
    )

    # Step 5: Verify the submitted credentials.
    if not password_hash or not verify_password(
        request.password,
        password_hash
    ):

        # Record failed authentication.
        log_event(
            event_type="login",
            status="failed",
            user_id=user_id,
            reason="Invalid credentials."
        )

        # Increment failed login attempts for existing active accounts.
        if password_hash:
            lockout = record_failed_login(
                request.username,
                password_hash
            )

            # Enforce the lockout when the failed attempt threshold is reached.
            if lockout and lockout["locked"]:
                reject_locked_login(user_id)

        # Return a generic response to avoid exposing account information.
        raise HTTPException(
            status_code=401,
            detail="Invalid username or password."
        )

    # Step 6: Create an authenticated session and atomically reset
    # failed login attempts. Recheck the account state before issuing
    # a session to prevent concurrent authentication bypasses.
    try:
        token = create_session(
            request.username,
            password_hash
        )

    except LoginLockedError:
        reject_locked_login(user_id)

    except ValueError:
        log_event(
            event_type="login",
            status="failed",
            user_id=user_id,
            reason="Account state changed during authentication."
        )

        raise HTTPException(
            status_code=401,
            detail="Invalid username or password."
        )

    # Step 7: Retrieve the user's assigned role.
    user_role = get_user_role(request.username)

    # Step 8: Record successful authentication.
    log_event(
        event_type="login",
        status="success",
        user_id=user_id,
        reason="User authenticated successfully."
    )

    # Step 9: Set the session cookie. HttpOnly prevents JavaScript access,
    # and SameSite=Lax limits cross-site cookie transmission.
    # Secure is disabled for local HTTP development; enable it for HTTPS deployment.
    response.set_cookie(
        key="session",
        value=token,
        httponly=True,
        secure=False,
        samesite="Lax",
        max_age=1800
    )

    # Step 10: Return authenticated account information and indicate
    # whether a mandatory password change is required.
    return {
        "authenticated": True,
        "username": request.username,
        "role": user_role,
        "must_change_password": get_must_change_password(request.username)
    }

# Revoke the authenticated session on the server and remove its browser cookie.
@app.post("/api/logout", status_code=201, dependencies=[Depends(require_csrf)])
def logout(response: Response, session: str | None = Cookie(default=None)):

    if session is not None:

        # Step 1: Identify the user before revoking the session
        current_session = get_session(session)

        # Step 2: Revoke the session in SQLite
        revoke_session(session)

        # Step 3: Record successful logout
        if current_session is not None:
            log_event(
                event_type="logout",
                status="success",
                user_id=current_session["user_id"],
                reason="User session revoked."
            )

    # Step 4: Remove session cookie from browser
    response.delete_cookie(
        key="session",
        path="/"
    )

    return {
        "status": "success",
        "response": "Logged out successfully."
    }


# Saved conversation endpoints (all require authentication).
# Return the authenticated user's recent conversations, subject to the requested limit.
@app.get("/api/conversations")
def api_list_conversations(
    limit: int = Query(default=50, ge=1, le=100),
    current_user: dict = Depends(get_current_user),
):
    return {"conversations": list_conversations(current_user["user_id"], limit)}


# Create a new conversation owned by the authenticated user.
@app.post("/api/conversations", status_code=201, dependencies=[Depends(require_csrf)])
def api_create_conversation(current_user: dict = Depends(get_current_user)):
    return create_conversation(current_user["user_id"])


# Retrieve a conversation and its messages only if it belongs to the authenticated user.
@app.get("/api/conversations/{conversation_id}")
def api_get_conversation(
    conversation_id: int,
    current_user: dict = Depends(get_current_user),
):
    # Return the same 404 for missing conversations and those owned by another user.
    result = get_conversation(current_user["user_id"], conversation_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return result


# Normalize and update the title of a conversation owned by the authenticated user.
@app.patch("/api/conversations/{conversation_id}", status_code=201, dependencies=[Depends(require_csrf)])
def api_rename_conversation(
    conversation_id: int,
    request: RenameConversationRequest,
    current_user: dict = Depends(get_current_user),
):
    # Collapse whitespace and reject titles that contain no visible text.
    title = ' '.join(request.title.split())
    if not title:
        raise HTTPException(status_code=422, detail="Conversation title cannot be blank.")
    if not rename_conversation(current_user["user_id"], conversation_id, title):
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return {"status": "success", "title": title}


# Delete a conversation only if it belongs to the authenticated user.
@app.delete("/api/conversations/{conversation_id}", status_code=201, dependencies=[Depends(require_csrf)])
def api_delete_conversation(
    conversation_id: int,
    current_user: dict = Depends(get_current_user),
):
    if not delete_conversation(current_user["user_id"], conversation_id):
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return {"status": "success"}


# Store a chat message and optional AI metadata in a user-owned conversation.
@app.post("/api/conversations/{conversation_id}/messages", status_code=201, dependencies=[Depends(require_csrf)])
def api_add_conversation_message(
    conversation_id: int,
    request: ConversationMessageRequest,
    current_user: dict = Depends(get_current_user),
):
    # The request model checks length; this also rejects whitespace-only messages.
    if not request.content.strip():
        raise HTTPException(status_code=422, detail="Message cannot be blank.")
    result = add_message(
        current_user["user_id"], conversation_id, request.role,
        request.content, request.ai_status, request.original_question,
        request.clarification_question,
    )
    if result is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return result


# Coordinate the reporting workflow from user question to AI-generated SQL,
# security validation, database execution, and explanation of the approved results.
# Correlate processing events through a shared audit request ID.
@app.post("/api/query", status_code=201, dependencies=[Depends(require_csrf), Depends(require_query_rate_limit)])
def process_query(
    request: QueryRequest,
    current_user: dict = Depends(get_current_user)
):

    # Reject questions containing only whitespace.
    if not request.question.strip():
        raise HTTPException(
            status_code=422,
            detail="Question cannot be blank."
        )

    # Retrieve only conversations owned by the current user.
    conversation = None

    if request.conversation_id is not None:
        conversation = get_conversation(
            current_user["user_id"],
            request.conversation_id
        )

        if conversation is None:
            raise HTTPException(
                status_code=404,
                detail="Conversation not found."
            )

    # Preserve the incoming text before any clarification rewrites the question.
    incoming_question = request.question

    # Step 1: Record the incoming question
    request_id = log_event(
        event_type="query_received",
        status="received",
        user_id=current_user["user_id"],
        user_question=request.question
    )

    # Step 2: Resolve clarification if this is a follow-up
    if request.original_question or request.clarification_question:

        # Both parts of the previous clarification are needed to reconstruct the question.
        if not (
            request.original_question
            and request.clarification_question
        ):
            raise HTTPException(
                status_code=400,
                detail="Incomplete clarification context."
            )

        try:
            request.question = resolve_question(
                request.original_question,
                request.clarification_question,
                request.question
            )

        except RuntimeError:
            log_event(
                event_type="clarification_resolution",
                status="error",
                user_id=current_user["user_id"],
                request_id=request_id,
                reason="Unable to resolve clarification."
            )

            raise HTTPException(
                status_code=503,
                detail="AI clarification service unavailable."
            )

        # Record the reconstructed question
        log_event(
            event_type="clarification_resolved",
            status="success",
            user_id=current_user["user_id"],
            request_id=request_id,
            user_question=request.question
        )


    # Build conversation history from the authenticated user's
    # saved messages, not from frontend-supplied history.
    agent_history = []

    if conversation is not None:
        messages = conversation["messages"]

        # The frontend saves the current user message before calling /api/query.
        # Remove a matching final user message to avoid sending it twice.
        if (
            messages
            and messages[-1]["role"] == "user"
            and messages[-1]["content"].strip() == incoming_question.strip()
        ):
            messages = messages[:-1]

        # Include up to 40 recent messages, limiting each to 6,000 characters.
        for message in messages[-40:]:
            if message["content"].strip():
                agent_history.append({
                    "role": message["role"],
                    "content": message["content"][:6000]
                })

        # Retrieve SQL context stored separately by the backend after successful execution.
        # Do not rely on approved_sql values supplied by the frontend.
        contexts = get_query_context(
            current_user["user_id"],
            request.conversation_id
        )

        # Include up to 10 recent successful SQL queries in chronological order.
        # This allows the agent to reference an earlier result set
        # instead of only the most recently executed query.
        for previous in contexts[-10:]:
            agent_history.append({
                "role": "assistant",
                "content": (
                    "Previous successfully executed database query "
                    f"for: {previous['user_question']}"
                ),
                "status": "success",
                "approved_sql": previous["approved_sql"]
            })


    # Step 3: Ask the AI agent for candidate SQL or a clarification.
    # AI-generated SQL is not considered authorized at this stage.
    try:
        ai_result = timed_call(
            "AI SQL generation",
            request_id,
            process_question,
            request.question,
            history=agent_history
        )

    except RuntimeError:
        log_event(
            event_type="AI",
            status="error",
            user_id=current_user["user_id"],
            request_id=request_id,
            reason="AI agent unavailable or returned an invalid response."
        )

        raise HTTPException(
            status_code=503,
            detail="AI agent not available."
        )

    # Step 4: Check AI response
    if not isinstance(ai_result, dict):
        raise HTTPException(
            status_code=502,
            detail="Invalid AI agent response."
        )

    ai_status = ai_result.get("status")

    # Step 5: Return a clarification without contacting the security proxy or database.
    if ai_status == "clarification_needed":

        clarification = ai_result.get("response")

        if not isinstance(clarification, str) or not clarification.strip():
            raise HTTPException(
                status_code=502,
                detail="Invalid clarification response."
            )

        log_event(
            event_type="clarification_requested",
            status="success",
            user_id=current_user["user_id"],
            request_id=request_id,
            reason=clarification
        )

        return {
            "status": "clarification_needed",
            "response": clarification,
            "original_question": request.question,
            "clarification_question": clarification,
            "columns": [],
            "rows": []
        }

    # Step 6: Return a generation failure without attempting database execution.
    if ai_status == "generation_failed":

        reason = ai_result.get("response") or "SQL generation failed."

        log_event(
            event_type="sql_generation",
            status="failed",
            user_id=current_user["user_id"],
            request_id=request_id,
            reason=reason
        )

        return {
            "status": "generation_failed",
            "response": reason,
            "columns": [],
            "rows": []
        }

    # Step 7: Verify the AI response contains a nonempty SQL string.
    # This checks the response format, not the safety of the SQL itself.
    sql_request = ai_result.get("sql")

    if (
        ai_status != "success"
        or not isinstance(sql_request, str)
        or not sql_request.strip()
    ):

        log_event(
            event_type="sql_generation",
            status="error",
            user_id=current_user["user_id"],
            request_id=request_id,
            reason="Invalid AI agent SQL response."
        )

        raise HTTPException(
            status_code=502,
            detail="Invalid AI agent response."
        )

    # Step 8: Record generated SQL
    log_event(
        event_type="sql_generated",
        status="success",
        user_id=current_user["user_id"],
        request_id=request_id,
        generated_sql=sql_request
    )

    # Step 9: Send candidate SQL and the server-derived user role to the security proxy.
    # The AI agent does not execute its generated SQL directly.
    try:
        result = timed_call(
            "Security proxy + database",
            request_id,
            validate_and_execute_sql,
            sql_request,
            role=current_user["role"]
        )

    except RuntimeError:
        log_event(
            event_type="security_proxy",
            status="error",
            user_id=current_user["user_id"],
            request_id=request_id,
            reason="Security proxy unavailable."
        )

        raise HTTPException(
            status_code=503,
            detail="Security service unavailable."
        )

        # Step 10: Require explicit approval from the security proxy.
        # Log the block reason for administrators and return a generic denial to the user.
    if result.get("allowed") is not True:
        log_event(
            event_type="security_validation",
            status="blocked",
            user_id=current_user["user_id"],
            request_id=request_id,
            reason=result.get("reason", "Query blocked."),
            tables_referenced=result.get("tables")
        )

        return {
            "status": "blocked",
            "response": "Your request was not permitted."
        }

        # Step 11: Record approved SQL
    log_event(
        event_type="security_validation",
        status="allowed",
        user_id=current_user["user_id"],
        request_id=request_id,
        reason=result.get("reason"),
        tables_referenced=result.get("tables"),
        row_count=result.get("row_count")
    )

    # Step 12: Pass the approved result columns and rows to the AI explanation service.
    try:
        explanation = timed_call(
            "AI result explanation",
            request_id,
            explain_results,
            request.question,
            result["columns"],
            result["rows"],
            sql=sql_request
        )

    except RuntimeError:
        log_event(
            event_type="AI_explanation",
            status="error",
            user_id=current_user["user_id"],
            request_id=request_id,
            reason="AI result explanation failed."
        )

        raise HTTPException(
            status_code=503,
            detail="AI explanation service unavailable."
        )

    # Save SQL context only after proxy approval, database execution, and explanation.
    # Future queries still require security validation even when they reference saved SQL.
    if conversation is not None:
        save_query_context(
            user_id=current_user["user_id"],
            conversation_id=request.conversation_id,
            user_question=request.question,
            approved_sql=sql_request
        )

    # Step 13: Return results to frontend
    return {
        "status": "success",
        "response": explanation,
        "columns": result["columns"],
        "rows": result["rows"],
        "approved_sql": sql_request
    }

# Record completion events reported by the authenticated replication service.
# TODO: Verify and repair this endpoint; it was marked broken in the original source.
@app.post("/api/replication_complete", status_code=201, dependencies=[Depends(require_replication_key)])
def replication_complete(request: ReplicationCompleteRequest):
    # Step 1: Build an audit reason from the replication event and completion time.
    reason = f"{request.event} at {request.datetime_completion}."

    if request.message:
        reason += f" {request.message}"

    # Translate the reported completion flag into an audit status.
    if request.completion:
        status = "Successful Replication"
    else:
        status = "Failed Replication"

    # Step 2: Record the replication event
    log_event(
        event_type="Replication",
        status=status,
        reason=reason,
    )

    return {
        "status": "success",
        "response": "Replication completion logged."
    }

# Verify the current password, store a new password hash, and invalidate existing sessions.
@app.post("/api/change_password", status_code=201, dependencies=[Depends(require_csrf)])
def user_change_password(
    request: ChangePasswordRequest,
    response: Response,
    current_user: dict = Depends(get_authenticated_user)
):

    # Get user information from the authenticated session
    username = current_user["username"]
    user_id = current_user["user_id"]

    # Step 1: Verify password confirmation
    if not password_match(request.new_password, request.confirm_password):

        log_event(
            event_type="password_change",
            status="failed",
            user_id=user_id,
            reason="New passwords do not match."
        )

        raise HTTPException(
            status_code=400,
            detail="New passwords do not match."
        )

    # Enforce the same 12-character minimum as initial administrator setup.
    if len(request.new_password) < 12:
        raise HTTPException(
            status_code=400,
            detail="New password must contain at least 12 characters."
        )

    # Step 2: Retrieve current password hash
    stored_hash = get_password_hash(username)

    # Step 3: Verify the user's current password
    if not stored_hash or not verify_password(request.old_password, stored_hash):

        log_event(
            event_type="password_change",
            status="failed",
            user_id=user_id,
            reason="Current password verification failed."
        )

        raise HTTPException(
            status_code=401,
            detail="Invalid credentials."
        )

    # Prevent users from reusing their current password
    if verify_password(request.new_password, stored_hash):
        log_event(
            event_type="password_change",
            status="failed",
            user_id=user_id,
            reason="New password matches current password."
        )

        raise HTTPException(
            status_code=400,
            detail="New password must be different from your current password."
        )

    # Step 4: Hash and store the new password; never store the plaintext password.
    new_hash = hash_password(request.new_password)
    change_password(username, new_hash)

    # Revoke all outstanding sessions, including the current browser session,
    # so old session tokens cannot be used after the password change.
    revoke_all_user_sessions(user_id)
    response.delete_cookie(key="session", path="/")

    # Step 5: Record successful password change
    log_event(
        event_type="password_change",
        status="success",
        user_id=user_id,
        reason="User password updated successfully."
    )

    return {
        "status": "success",
        "response": "Password changed successfully."
    }


# ADMIN ONLY CONTROLS

# Create a user account and return its generated temporary password to the administrator.
@app.post("/api/add_user", status_code=201, dependencies=[Depends(require_csrf)])
def admin_new_user(
    request: NewUserRequest,
    admin: dict = Depends(require_admin)
):

    # Step 1: Generate temporary password
    password = generate_password()

    # Step 2: Hash the password
    hashed_password = hash_password(password)

    # Step 3: Save account to database
    try:
        add_user(request.username, hashed_password, request.role)

    except sqlite3.IntegrityError:
        log_event(
            event_type="user_creation",
            status="failed",
            user_id=admin["user_id"],
            reason=f"Account creation rejected for username '{request.username}' due to a database constraint."
        )

        raise HTTPException(
            status_code=409,
            detail="Unable to create user. Username or account details may conflict."
        )

    except ValueError as error:
        message = str(error)
        if message == "User already exists.":
            raise HTTPException(status_code=409, detail=message)
        raise HTTPException(status_code=400, detail=message)

    # Step 4: Record successful account creation
    log_event(
        event_type="user_creation",
        status="success",
        user_id=admin["user_id"],
        reason=f"Created user '{request.username}' with role '{request.role}'."
    )

    # Step 5: Return the temporary password to the requesting administrator.
    # The audit event above intentionally excludes the password.
    return {
        "status": "success",
        "response": f"User created successfully. First-time password is {password}"
    }


# Replace a target user's password with a temporary password for use at the next sign-in.
@app.post("/api/admin/reset_password", status_code=201, dependencies=[Depends(require_csrf)])
def admin_reset_user_password(
    request: AdminPasswordResetRequest,
    admin: dict = Depends(require_admin)
):
    # Normalize the target username before looking up the account.
    username = request.username.strip()
    target_user_id = get_user_id(username)

    if target_user_id is None:
        raise HTTPException(status_code=404, detail="User not found or inactive.")

    # Administrators must use the normal change-password workflow for their own account.
    if target_user_id == admin["user_id"]:
        raise HTTPException(
            status_code=403,
            detail="Use Change Password to update your own administrator password."
        )

    # Generate a new temporary password and pass only its hash to the user module.
    temporary_password = generate_password()
    try:
        admin_reset_password(username, hash_password(temporary_password))
    except ValueError:
        raise HTTPException(status_code=404, detail="User not found or inactive.")

    log_event(
        event_type="admin_password_reset",
        status="success",
        user_id=admin["user_id"],
        reason=f"Administrator forced a password reset for user '{username}'."
    )

    return {
        "status": "success",
        "username": username,
        "temporary_password": temporary_password,
        "must_change_password": True
    }

# Deactivate an active account without allowing administrators to deactivate themselves.
@app.post("/api/delete_user", status_code=201, dependencies=[Depends(require_csrf)])
def admin_delete_user(
    request: DeleteUserRequest,
    admin: dict = Depends(require_admin)
):

    # Step 1: Find the active user
    target_user_id = get_user_id(request.username)

    # Step 2: Verify the user exists and is active
    if target_user_id is None:
        log_event(
            event_type="user_deletion",
            status="failed",
            user_id=admin["user_id"],
            reason=f"User '{request.username}' not found or inactive."
        )

        raise HTTPException(
            status_code=404,
            detail="User not found."
        )

    # Step 3: Prevent administrators from deleting themselves
    if target_user_id == admin["user_id"]:
        log_event(
            event_type="user_deletion",
            status="blocked",
            user_id=admin["user_id"],
            reason="Administrator attempted to deactivate their own account."
        )

        raise HTTPException(
            status_code=403,
            detail="You cannot deactivate your own account."
        )

    # Step 4: Deactivate the account in SQLite
    delete_user(request.username)

    # Step 5: Record the successful deactivation
    log_event(
        event_type="user_deletion",
        status="success",
        user_id=admin["user_id"],
        reason=f"Deactivated user '{request.username}'."
    )

    return {
        "status": "success",
        "response": f"User '{request.username}' deactivated successfully."
    }

# Reactivate an existing inactive account.
@app.post("/api/activate_user", status_code=201, dependencies=[Depends(require_csrf)])
def admin_activate_user(
    request: DeleteUserRequest,
    admin: dict = Depends(require_admin)
):
    try:
        activate_user(request.username)
    except ValueError:
        raise HTTPException(status_code=404, detail="User not found or already active.")

    log_event(
        event_type="user_activation",
        status="success",
        user_id=admin["user_id"],
        reason=f"Reactivated user '{request.username}'."
    )
    return {"status": "success", "response": "User reactivated successfully."}

# Retrieve the administrator's account listing, including inactive accounts.
@app.get("/api/get_users_for_admin")
def get_users_for_admin(
        admin: dict = Depends(require_admin)
):
    current_users = admin_get_users()
    return current_users

# Retrieve filtered audit events, pagination metadata, and available filter options.
@app.get('/api/logs')
def view_logs(
    limit: int = Query(default=50, ge=1, le=100),
    page: int = Query(default=1, ge=1),
    request_id: str | None = None,
    username: str | None = None,
    event_type: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    admin: dict = Depends(require_admin),
):
    # Reject reversed date ranges before building the audit filters.
    if start_date and end_date and start_date > end_date:
        raise HTTPException(status_code=422, detail='From date must not be after To date.')

    # Convert validated dates to the ISO strings used by the audit persistence layer.
    from_day = start_date.isoformat() if start_date else None
    to_day = end_date.isoformat() if end_date else None
    filters = {
        'request_id': request_id,
        'username': username,
        'event_type': event_type,
        'start_date': from_day,
        'end_date': to_day,
    }
    # Apply identical filters to the total count and the current page of records.
    total = count_audit_logs(**filters)
    logs = get_audit_logs(limit=limit, offset=(page - 1) * limit, **filters)

    return {
        'status': 'success',
        'logs': logs,
        'total': total,
        'page': page,
        'page_size': limit,
        'pages': max(1, (total + limit - 1) // limit),
        'filters': get_audit_log_filter_options(),
    }

# Validate and update a target user's role and record the outcome in the audit log.
@app.post("/api/change_user_role", status_code=201, dependencies=[Depends(require_csrf)])
def admin_change_user_role(
    request: ChangeRoleRequest,
    admin: dict = Depends(require_admin)
):

    # Step 1: Retrieve the user's current role
    old_role = get_user_role(request.username)

    # Step 2: Verify the target user exists
    if old_role is None:
        log_event(
            event_type="role_change",
            status="failed",
            user_id=admin["user_id"],
            reason=f"Target user '{request.username}' not found."
        )

        raise HTTPException(
            status_code=404,
            detail="User not found."
        )

    # Step 3: Validate the requested role
    if request.role not in ("user", "manager", "admin"):
        log_event(
            event_type="role_change",
            status="failed",
            user_id=admin["user_id"],
            reason=f"Invalid role requested for '{request.username}'."
        )

        raise HTTPException(
            status_code=400,
            detail="Invalid user role."
        )

    # Step 4: Check whether the role is already assigned
    if old_role == request.role:
        log_event(
            event_type="role_change",
            status="unchanged",
            user_id=admin["user_id"],
            reason=f"User '{request.username}' already has role '{old_role}'."
        )

        return {
            "status": "success",
            "response": "User already has the requested role."
        }

    # Prevent administrators from removing their own administrative privileges.
    if (
            get_user_id(request.username) == admin["user_id"]
            and request.role != "admin"
    ):
        log_event(
            event_type="role_change",
            status="blocked",
            user_id=admin["user_id"],
            reason="Administrator attempted to remove their own administrative privileges."
        )

        raise HTTPException(
            status_code=403,
            detail="You cannot change your own administrator role."
        )

    # Step 5: Update the user's role in persistent storage.
    change_user_role(request.username, request.role)

    # Step 6: Record the successful role change
    log_event(
        event_type="role_change",
        status="success",
        user_id=admin["user_id"],
        reason=(
            f"Changed user '{request.username}' "
            f"from '{old_role}' to '{request.role}'."
        )
    )

    return {
        "status": "success",
        "response": f"User role changed successfully to {request.role}"
    }



# ADMIN AND MANAGER CONTROLS

# Retrieve the active-user listing for managers and administrators.
@app.get("/api/get_users_for_manager")
def get_users_for_manager(
    manager: dict = Depends(require_manager)
):
    current_users = manager_get_users()
    return current_users

# Retrieve aggregated AI request metrics for managers and administrators.
# Return summary statistics without exposing individual audit records,
# user questions, generated SQL, or security rejection details.
@app.get("/api/manager/metrics")
def get_manager_metrics(
    response: Response,
    manager: dict = Depends(require_manager)
):
    response.headers["Cache-Control"] = "no-store"

    return get_dashboard_metrics()




# Serve the frontend through FastAPI for the local deployment.
# Mount the root path after all API routes so it does not intercept them.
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