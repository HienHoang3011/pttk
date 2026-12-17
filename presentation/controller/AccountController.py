from __future__ import annotations

from typing import List, Optional

from application.service.AccountService import AccountService
from domain.Account import Account


class AccountController:
    """Registration, sign-in and access administration."""

    def __init__(self, service: AccountService) -> None:
        self._service = service

    def register(self, email: str, password: str, displayName: str, phoneNumber: str, profile: str,
                 businessContactName: Optional[str] = None) -> Account:
        return self._service.register(email, password, displayName, phoneNumber, profile, businessContactName)

    def signIn(self, email: str, password: str) -> Account:
        return self._service.signIn(email, password)

    def currentAccount(self, accountId: int) -> Optional[Account]:
        return self._service.currentAccount(accountId)

    def listAccounts(self, staffId: int) -> List[Account]:
        return self._service.listAccounts(staffId)

    def setAccountStatus(self, staffId: int, accountId: int, status: str, reason: str) -> Account:
        return self._service.setAccountStatus(staffId, accountId, status, reason)

    def assignStaffRole(self, staffId: int, accountId: int, roleName: str, reason: str) -> Account:
        return self._service.assignStaffRole(staffId, accountId, roleName, reason)
