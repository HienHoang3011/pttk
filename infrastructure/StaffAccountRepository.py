from __future__ import annotations

from typing import Optional

from domain.StaffAccount import StaffAccount
from infrastructure.AccountRepository import AccountRepository
from infrastructure.Database import Database


class StaffAccountRepository:
    def __init__(self, database: Database, accounts: AccountRepository) -> None:
        self._database = database
        self._accounts = accounts

    def findById(self, staffId: int) -> Optional[StaffAccount]:
        row = self._database.queryOne("SELECT accountId FROM StaffAccount WHERE staffAccountId = ?", (staffId,))
        return self._accounts.findById(row["accountId"]).staffAccount if row else None
