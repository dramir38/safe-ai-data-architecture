
--users TABLE
--user_id stores PK
--username stores unique username
--password_hash stores hashed password associated with username
--role stores the users assigned role
--is_active tells if the users account is active or disabled
--created_at stores the date/time the user was created_at
--updated_at stores the last date/time any data was altered

--sessions table
--session_id stores PK
--user_id stores the associated user
--token_hash stores the hashed token
--created_at stores date/time the token was generated
--expires_at stores date/time the token expires
--revoked_at stores logout date/time

--audit_logs table
--log_id stores PK
--request_id links all log events associated with the same request
--user_id stores identified user_id
--timestamp stores date/time event occurred
--event_type stores validation, execution, login, logout
--status stores allowed, blocked, success, error
--reason stores proxy decision or error handling
--user_question stores natural language question
--generated_sql stores ai's generated sql
--tables_referenced stores tables identified in the generated SQL
--row_count stores the number of rows returned
--execution_time_ms stores database execution time
--response_sent stores whether the backend sent a response to the client


CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL
        CHECK (role IN ('user', 'manager', 'admin')),
    is_active INTEGER NOT NULL DEFAULT 1
        CHECK (is_active IN (0, 1)),
    must_change_password INTEGER NOT NULL DEFAULT 0
        CHECK (must_change_password IN (0, 1)),
    failed_login_attempts INTEGER NOT NULL DEFAULT 0 CHECK (failed_login_attempts >= 0),
    locked_until TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    session_id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL,
    token_hash TEXT NOT NULL UNIQUE,
    csrf_token_hash TEXT,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    revoked_at TEXT,

    FOREIGN KEY (user_id)
        REFERENCES users(user_id)
        ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS audit_logs (
    log_id INTEGER PRIMARY KEY,
    request_id TEXT NOT NULL,
    user_id INTEGER,
    timestamp TEXT NOT NULL,

    event_type TEXT NOT NULL,
    status TEXT NOT NULL,
    reason TEXT,

    user_question TEXT,
    generated_sql TEXT,

    tables_referenced TEXT,
    row_count INTEGER,
    execution_time_ms REAL,
    response_sent INTEGER
        CHECK (response_sent IN (0, 1)),

    FOREIGN KEY (user_id)
        REFERENCES users(user_id)
        ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_audit_user
ON audit_logs(user_id);

CREATE INDEX IF NOT EXISTS idx_audit_request
ON audit_logs(request_id);

CREATE INDEX IF NOT EXISTS idx_audit_timestamp
ON audit_logs(timestamp);

-- User-owned saved chat history. Existing SQLite databases receive these tables
-- automatically at startup because initialize_database executes this schema.
CREATE TABLE IF NOT EXISTS conversations (
    conversation_id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL,
    title TEXT NOT NULL DEFAULT 'New chat',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_conversations_user_updated
ON conversations(user_id, updated_at DESC);

CREATE TABLE IF NOT EXISTS conversation_messages (
    message_id INTEGER PRIMARY KEY,
    conversation_id INTEGER NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
    content TEXT NOT NULL,
    ai_status TEXT,
    original_question TEXT,
    clarification_question TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (conversation_id)
        REFERENCES conversations(conversation_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_conversation_messages_order
ON conversation_messages(conversation_id, message_id);

-- SQL context recorded by the backend after successful execution.
-- Frontend chat messages remain stored separately.
CREATE TABLE IF NOT EXISTS conversation_query_context (
    context_id INTEGER PRIMARY KEY,
    conversation_id INTEGER NOT NULL,
    user_question TEXT NOT NULL,
    approved_sql TEXT NOT NULL,
    created_at TEXT NOT NULL,

    FOREIGN KEY (conversation_id)
        REFERENCES conversations(conversation_id)
        ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_conversation_query_context
ON conversation_query_context(conversation_id, context_id);

CREATE TABLE IF NOT EXISTS api_rate_limits (
    user_id INTEGER NOT NULL,
    endpoint TEXT NOT NULL,
    window_start INTEGER NOT NULL,
    request_count INTEGER NOT NULL DEFAULT 0,

    PRIMARY KEY (user_id, endpoint),

    FOREIGN KEY (user_id)
        REFERENCES users(user_id)
        ON DELETE CASCADE
);