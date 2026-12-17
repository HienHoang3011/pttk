from __future__ import annotations

from typing import Any, Dict, List, Optional

from infrastructure.Database import Database


class AuditLog:
    """Append-only evidence of who changed what, when and why (BR05, NFR02).

    Order status history (FR12, FR20), stock movements (FR15), support decisions (FR27)
    and provider results with an unknown reference (FR26) are read from here.
    """

    def __init__(self, database: Database) -> None:
        self._database = database

    def record(self, at: str, actor: str, action: str, entity: str, entityId: object,
               previousState: Optional[str] = None, newState: Optional[str] = None,
               reason: Optional[str] = None) -> None:
        self._database.execute(
            "INSERT INTO evidence.AuditEntry (at, actor, action, entity, entityId, previousState, "
            "newState, reason) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (at, actor, action, entity, str(entityId), previousState, newState, reason))

    def historyOf(self, entity: str, entityId: object) -> List[Dict[str, Any]]:
        return self._database.query(
            "SELECT at, actor, action, previousState, newState, reason FROM evidence.AuditEntry "
            "WHERE entity = ? AND entityId = ? ORDER BY entryId", (entity, str(entityId)))
