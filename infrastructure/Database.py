from __future__ import annotations

import sqlite3
import threading
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence

SCHEMA_FILE = Path(__file__).resolve().parent.parent / "NorthfieldMarketplace.ddl"

# Evidence that Chapter 4 requires but keeps out of the 23 domain tables. It sits in an
# attached file, so one SQLite transaction still covers both the records and their audit entry.
EVIDENCE_SCHEMA = (
    """CREATE TABLE IF NOT EXISTS evidence.AuditEntry (
         entryId INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, actor TEXT NOT NULL,
         action TEXT NOT NULL, entity TEXT NOT NULL, entityId TEXT NOT NULL,
         previousState TEXT, newState TEXT, reason TEXT)""",
    "CREATE INDEX IF NOT EXISTS evidence.AuditEntity ON AuditEntry(entity, entityId)",
    """CREATE TABLE IF NOT EXISTS evidence.CheckoutContext (
         checkoutRef TEXT PRIMARY KEY, request TEXT NOT NULL, stagedAt TEXT NOT NULL)""",
)


class Database:
    """Run each local transaction against one SQLite connection.

    Successful writes commit together and a failed action rolls back all of them.
    """

    def __init__(self, path: str = ":memory:") -> None:
        self.path = path
        self._lock = threading.RLock()
        self._depth = 0
        self._connection = sqlite3.connect(path, isolation_level=None, check_same_thread=False, timeout=15)
        self._connection.row_factory = sqlite3.Row
        evidence = path if path == ":memory:" else str(Path(path).with_suffix(".evidence.db"))
        self._connection.execute("ATTACH DATABASE ? AS evidence", (evidence,))
        self._connection.execute("PRAGMA foreign_keys = ON")

    def createSchema(self) -> None:
        """Create the tables when the database is empty."""
        with self._lock:
            if not self.query("SELECT 1 FROM main.sqlite_master WHERE name = 'Account'"):
                self._connection.executescript(SCHEMA_FILE.read_text(encoding="utf-8"))
            for statement in EVIDENCE_SCHEMA:
                self._connection.execute(statement)

    def execute(self, statement: str, parameters: Sequence[Any] = ()) -> int:
        """Return the new key for an INSERT and the number of changed rows otherwise."""
        with self._lock:
            cursor = self._connection.execute(statement, tuple(parameters))
            return cursor.lastrowid if statement.lstrip()[:6].upper() == "INSERT" else cursor.rowcount

    def query(self, statement: str, parameters: Sequence[Any] = ()) -> List[Dict[str, Any]]:
        with self._lock:
            return [dict(row) for row in self._connection.execute(statement, tuple(parameters))]

    def queryOne(self, statement: str, parameters: Sequence[Any] = ()) -> Optional[Dict[str, Any]]:
        rows = self.query(statement, parameters)
        return rows[0] if rows else None

    def transaction(self, action: Callable[[], Any]) -> Any:
        """Run the action in one write transaction. A nested call joins the outer one."""
        with self._lock:
            if self._depth:
                return action()
            self._connection.execute("BEGIN IMMEDIATE")
            self._depth = 1
            try:
                result = action()
                self._connection.execute("COMMIT")
                return result
            except BaseException:
                self._connection.execute("ROLLBACK")
                raise
            finally:
                self._depth = 0

    def close(self) -> None:
        with self._lock:
            self._connection.close()

    # Small helpers for the repositories.

    def store(self, table: str, key: str, identifier: Optional[int], values: Dict[str, Any]) -> int:
        """Insert a new row or update the existing one, and return its key."""
        columns = list(values)
        if identifier is None:
            marks = ", ".join("?" * len(columns))
            return self.execute(f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({marks})",
                                [values[c] for c in columns])
        assignments = ", ".join(f"{c} = ?" for c in columns)
        self.execute(f"UPDATE {table} SET {assignments} WHERE {key} = ?",
                     [values[c] for c in columns] + [identifier])
        return identifier

    @staticmethod
    def marks(values: Sequence[Any]) -> str:
        return ", ".join("?" * len(values))
