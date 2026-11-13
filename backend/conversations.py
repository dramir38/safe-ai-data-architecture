"""SQLite persistence for user-owned chat history (no AI or proxy dependencies)."""
from contextlib import closing
from datetime import datetime, timezone
from sqlite_db import get_connection


def _now():
    return datetime.now(timezone.utc).isoformat()


def _conversation(row):
    return dict(row) if row is not None else None


def create_conversation(user_id: int):
    now = _now()
    with closing(get_connection()) as conn, conn:
        cursor = conn.execute(
            "INSERT INTO conversations (user_id, title, created_at, updated_at) "
            "VALUES (?, 'New chat', ?, ?)",
            (user_id, now, now),
        )
        return {"conversation_id": cursor.lastrowid, "title": "New chat",
                "created_at": now, "updated_at": now}


def list_conversations(user_id: int, limit: int = 50):
    with closing(get_connection()) as conn:
        rows = conn.execute(
            "SELECT conversation_id, title, created_at, updated_at "
            "FROM conversations WHERE user_id = ? "
            "ORDER BY updated_at DESC, conversation_id DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
        return [dict(row) for row in rows]


def get_conversation(user_id: int, conversation_id: int):
    with closing(get_connection()) as conn:
        header = conn.execute(
            "SELECT conversation_id, title, created_at, updated_at "
            "FROM conversations WHERE user_id = ? AND conversation_id = ?",
            (user_id, conversation_id),
        ).fetchone()
        if header is None:
            return None
        messages = conn.execute(
            "SELECT message_id, role, content, ai_status, original_question, "
            "clarification_question, created_at FROM conversation_messages "
            "WHERE conversation_id = ? ORDER BY message_id ASC",
            (conversation_id,),
        ).fetchall()
        return {**dict(header), "messages": [dict(m) for m in messages]}


def rename_conversation(user_id: int, conversation_id: int, title: str):
    with closing(get_connection()) as conn, conn:
        cur = conn.execute(
            "UPDATE conversations SET title = ?, updated_at = ? "
            "WHERE conversation_id = ? AND user_id = ?",
            (title, _now(), conversation_id, user_id),
        )
        return cur.rowcount > 0


def delete_conversation(user_id: int, conversation_id: int):
    with closing(get_connection()) as conn, conn:
        cur = conn.execute(
            "DELETE FROM conversations WHERE conversation_id = ? AND user_id = ?",
            (conversation_id, user_id),
        )
        return cur.rowcount > 0


def add_message(user_id: int, conversation_id: int, role: str, content: str,
                ai_status: str | None = None,
                original_question: str | None = None,
                clarification_question: str | None = None):
    """Verify ownership inside the same transaction as the insertion."""
    now = _now()
    with closing(get_connection()) as conn, conn:
        owner = conn.execute(
            "SELECT title FROM conversations WHERE conversation_id = ? AND user_id = ?",
            (conversation_id, user_id),
        ).fetchone()
        if owner is None:
            return None
        cur = conn.execute(
            "INSERT INTO conversation_messages "
            "(conversation_id, role, content, ai_status, original_question, "
            "clarification_question, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (conversation_id, role, content, ai_status, original_question,
             clarification_question, now),
        )
        # The initial user question automatically becomes the title, but later
        # messages never overwrite a custom title or an existing chat title.
        if role == 'user' and owner['title'] == 'New chat':
            question_count = conn.execute(
                "SELECT COUNT(*) FROM conversation_messages "
                "WHERE conversation_id = ? AND role = 'user'",
                (conversation_id,),
            ).fetchone()[0]
            if question_count == 1:
                title = ' '.join(content.split())[:65].rstrip()
                conn.execute(
                    "UPDATE conversations SET title = ? WHERE conversation_id = ?",
                    (title or 'New chat', conversation_id),
                )
        conn.execute(
            "UPDATE conversations SET updated_at = ? WHERE conversation_id = ?",
            (now, conversation_id),
        )
        return {"message_id": cur.lastrowid, "role": role, "content": content,
                "ai_status": ai_status, "original_question": original_question,
                "clarification_question": clarification_question, "created_at": now}


def save_query_context(
    user_id: int,
    conversation_id: int,
    user_question: str,
    approved_sql: str
):
    """Save SQL associated with an authenticated user's conversation.

    Only the backend should call this after successful validation
    and database execution.
    """
    with closing(get_connection()) as conn, conn:
        cursor = conn.execute(
            """
            INSERT INTO conversation_query_context
                (conversation_id, user_question, approved_sql, created_at)
            SELECT conversation_id, ?, ?, ?
            FROM conversations
            WHERE conversation_id = ? AND user_id = ?
            """,
            (user_question, approved_sql, _now(),
             conversation_id, user_id)
        )

        return cursor.lastrowid if cursor.rowcount == 1 else None


def get_query_context(user_id: int, conversation_id: int):
    """Retrieve trusted SQL history for a conversation owned by this user."""
    with closing(get_connection()) as conn:
        rows = conn.execute(
            """
            SELECT qc.context_id, qc.user_question,
                   qc.approved_sql, qc.created_at
            FROM conversation_query_context AS qc
            JOIN conversations AS c
                ON qc.conversation_id = c.conversation_id
            WHERE c.conversation_id = ? AND c.user_id = ?
            ORDER BY qc.context_id ASC
            """,
            (conversation_id, user_id)
        ).fetchall()

        return [dict(row) for row in rows]
