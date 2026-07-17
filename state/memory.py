"""Conversation state and session memory management wrappers.

This module provides in-memory and SQLite-backed implementations of the
agents SDK Session protocol, allowing conversation history persistence.
"""

import importlib
import json
import sqlite3
from typing import Any, Dict, List, Optional, Tuple
from agents.memory import SessionABC
from agents.items import TResponseInputItem
from utils.logging import get_logger
from config import settings

logger = get_logger("state.memory")


def serialize_item(item: Any) -> Tuple[str, str, str, bool]:
    """Serializes a conversation history item into storage parameters.

    Args:
        item: A TResponseInputItem instance (Pydantic model or TypedDict).

    Returns:
        Tuple[str, str, str, bool]: (module_name, class_name, json_data, is_pydantic)
    """
    module_name = item.__class__.__module__
    class_name = item.__class__.__name__

    if hasattr(item, "model_dump_json"):
        json_data = item.model_dump_json()
        is_pydantic = True
    else:
        json_data = json.dumps(item, default=str)
        is_pydantic = False

    return module_name, class_name, json_data, is_pydantic


def deserialize_item(module_name: str, class_name: str, json_data: str, is_pydantic: bool) -> Any:
    """Reconstructs a conversation history item from stored parameters.

    Args:
        module_name: Module path of the class.
        class_name: Name of the class.
        json_data: Serialized JSON representation.
        is_pydantic: True if the item is a Pydantic model.

    Returns:
        Any: The reconstructed conversation history item.
    """
    if not is_pydantic or class_name == "dict":
        return json.loads(json_data)

    try:
        module = importlib.import_module(module_name)
        cls = getattr(module, class_name)
        return cls.model_validate_json(json_data)
    except (ImportError, AttributeError, ValueError) as e:
        logger.error(
            f"Failed to dynamically deserialize {module_name}.{class_name}: {e}. "
            "Falling back to dictionary decoding."
        )
        return json.loads(json_data)


class InMemorySession(SessionABC):
    """Volatile, process-lifetime conversation session storage."""

    def __init__(self, session_id: str):
        """Initializes the in-memory session.

        Args:
            session_id: Unique identifier for this session.
        """
        super().__init__()
        self._session_id = session_id
        self._history: List[TResponseInputItem] = []
        logger.info(f"Initialized InMemorySession: {session_id}")

    @property
    def session_id(self) -> str:
        """The session identifier."""
        return self._session_id

    async def add_items(self, items: List[TResponseInputItem]) -> None:
        """Appends list of items to the session history.

        Args:
            items: Conversation history items to add.
        """
        self._history.extend(items)
        logger.debug(f"Session {self._session_id}: Added {len(items)} items. Total = {len(self._history)}")

    async def get_items(self, limit: Optional[int] = None) -> List[TResponseInputItem]:
        """Retrieves items from the session history.

        Args:
            limit: Maximum number of items to return from the end of the history.

        Returns:
            List[TResponseInputItem]: The retrieved items.
        """
        if limit is not None:
            return self._history[-limit:]
        return list(self._history)

    async def pop_item(self) -> Optional[TResponseInputItem]:
        """Pops and returns the last item from history.

        Returns:
            Optional[TResponseInputItem]: The popped item or None if empty.
        """
        if self._history:
            item = self._history.pop()
            logger.debug(f"Session {self._session_id}: Popped item.")
            return item
        return None

    async def clear_session(self) -> None:
        """Empties all items from the session history."""
        self._history.clear()
        logger.info(f"Session {self._session_id}: History cleared.")


class SqliteSession(SessionABC):
    """Persistent database-backed conversation session storage."""

    def __init__(self, session_id: str, db_path: str):
        """Initializes the SQLite session and ensures tables exist.

        Args:
            session_id: Unique identifier for this session.
            db_path: Path to the SQLite database file.
        """
        super().__init__()
        self._session_id = session_id
        self._db_path = db_path
        self._init_db()
        logger.info(f"Initialized SqliteSession: {session_id} using DB {db_path}")

    @property
    def session_id(self) -> str:
        """The session identifier."""
        return self._session_id

    def _init_db(self) -> None:
        """Creates the conversation history table if it does not exist."""
        conn = sqlite3.connect(self._db_path)
        try:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS conversation_history (
                    session_id TEXT,
                    item_index INTEGER,
                    module_name TEXT,
                    class_name TEXT,
                    data TEXT,
                    is_pydantic INTEGER,
                    PRIMARY KEY (session_id, item_index)
                )
                """
            )
            conn.commit()
        finally:
            conn.close()

    async def add_items(self, items: List[TResponseInputItem]) -> None:
        """Appends list of items to the database.

        Args:
            items: Conversation history items to add.
        """
        if not items:
            return

        conn = sqlite3.connect(self._db_path)
        try:
            # Query the next index offset
            cursor = conn.execute(
                "SELECT COALESCE(MAX(item_index), -1) FROM conversation_history WHERE session_id = ?",
                (self._session_id,),
            )
            max_idx = cursor.fetchone()[0]
            start_idx = max_idx + 1

            # Insert all serialized items
            insert_data = []
            for idx, item in enumerate(items):
                module, clazz, data, is_pydantic = serialize_item(item)
                insert_data.append(
                    (self._session_id, start_idx + idx, module, clazz, data, 1 if is_pydantic else 0)
                )

            conn.executemany(
                """
                INSERT INTO conversation_history (session_id, item_index, module_name, class_name, data, is_pydantic)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                insert_data,
            )
            conn.commit()
        finally:
            conn.close()
        logger.debug(f"SqliteSession {self._session_id}: Saved {len(items)} items to DB.")

    async def get_items(self, limit: Optional[int] = None) -> List[TResponseInputItem]:
        """Retrieves items from the database.

        Args:
            limit: Maximum number of items to return from the end of the history.

        Returns:
            List[TResponseInputItem]: The retrieved items.
        """
        query = """
            SELECT module_name, class_name, data, is_pydantic
            FROM conversation_history
            WHERE session_id = ?
            ORDER BY item_index ASC
        """
        params: List[Any] = [self._session_id]

        if limit is not None:
            # To get the last N records ordered chronologically, we wrap the query
            query = f"""
                SELECT module_name, class_name, data, is_pydantic FROM (
                    SELECT module_name, class_name, data, is_pydantic, item_index
                    FROM conversation_history
                    WHERE session_id = ?
                    ORDER BY item_index DESC
                    LIMIT ?
                ) ORDER BY item_index ASC
            """
            params.append(limit)

        items = []
        conn = sqlite3.connect(self._db_path)
        try:
            cursor = conn.execute(query, params)
            for row in cursor.fetchall():
                module_name, class_name, data, is_pydantic = row
                items.append(deserialize_item(module_name, class_name, data, bool(is_pydantic)))
        finally:
            conn.close()
        return items

    async def pop_item(self) -> Optional[TResponseInputItem]:
        """Pops and returns the last item from the database.

        Returns:
            Optional[TResponseInputItem]: The popped item or None if empty.
        """
        conn = sqlite3.connect(self._db_path)
        try:
            cursor = conn.execute(
                """
                SELECT item_index, module_name, class_name, data, is_pydantic
                FROM conversation_history
                WHERE session_id = ?
                ORDER BY item_index DESC
                LIMIT 1
                """,
                (self._session_id,),
            )
            row = cursor.fetchone()
            if not row:
                return None

            item_idx, module_name, class_name, data, is_pydantic = row
            conn.execute(
                "DELETE FROM conversation_history WHERE session_id = ? AND item_index = ?",
                (self._session_id, item_idx),
            )
            conn.commit()
        finally:
            conn.close()

        logger.debug(f"SqliteSession {self._session_id}: Popped item at index {item_idx}.")
        return deserialize_item(module_name, class_name, data, bool(is_pydantic))

    async def clear_session(self) -> None:
        """Deletes all items matching session_id from the database."""
        conn = sqlite3.connect(self._db_path)
        try:
            conn.execute("DELETE FROM conversation_history WHERE session_id = ?", (self._session_id,))
            conn.commit()
        finally:
            conn.close()
        logger.info(f"SqliteSession {self._session_id}: History cleared in DB.")


class SessionManager:
    """Unified manager for retrieving and caching active conversation sessions."""

    def __init__(self):
        """Initializes the manager cache."""
        self._active_sessions: Dict[str, SessionABC] = {}

    def get_session(self, session_id: str) -> SessionABC:
        """Retrieves or creates a session for the specified ID based on settings.

        Args:
            session_id: Unique identifier for the conversation session.

        Returns:
            SessionABC: A configured conversation session instance.
        """
        if session_id in self._active_sessions:
            return self._active_sessions[session_id]

        backend = settings.session_backend.lower()
        session: SessionABC

        if backend == "sqlite":
            session = SqliteSession(session_id, settings.sqlite_db_path)
        else:
            session = InMemorySession(session_id)

        self._active_sessions[session_id] = session
        return session

    def remove_session(self, session_id: str) -> None:
        """Removes a session from the manager cache.

        Args:
            session_id: Unique identifier for the session to remove.
        """
        if session_id in self._active_sessions:
            del self._active_sessions[session_id]
            logger.debug(f"Removed session {session_id} from active cache.")


# Export global instance for framework usage
session_manager = SessionManager()
