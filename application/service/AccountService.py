from __future__ import annotations

import base64
import hashlib
import hmac
import os
import re
from typing import List, Optional

from application.service.AccessPolicy import AccessPolicy
from application.service.timing import utcNow
from domain.Account import Account
from domain.Customer import Customer
from domain.Seller import Seller
from domain.StaffAccount import StaffAccount
from domain.errors import AccessDenied, NotFound, RuleViolation
from domain.statuses import AccountStatus, StaffRole
from infrastructure.AccountRepository import AccountRepository
from infrastructure.AuditLog import AuditLog
from infrastructure.Database import Database


class AccountService:
    """Registration, sign-in and access administration (FR01, FR22, UC01, UC08, UC23)."""

    _SCRYPT = {"n": 2 ** 14, "r": 8, "p": 1}

    def __init__(self, database: Database, accounts: AccountRepository, policy: AccessPolicy,
                 audit: AuditLog) -> None:
        self._database = database
        self._accounts = accounts
        self._policy = policy
        self._audit = audit
        self._unknownAccountHash = self.hashPassword(os.urandom(8).hex())

    def register(self, email: str, password: str, displayName: str, phoneNumber: str,
                 profile: str, businessContactName: Optional[str] = None) -> Account:
        email, displayName = (email or "").strip().lower(), (displayName or "").strip()
        phoneNumber = (phoneNumber or "").strip()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            raise RuleViolation("Enter a valid email address.")
        if len(password or "") < 8:
            raise RuleViolation("The password needs at least 8 characters.")
        if not displayName or not phoneNumber:
            raise RuleViolation("Enter your name and phone number.")
        if profile not in ("Customer", "Seller"):
            raise RuleViolation("Choose a customer or a seller account.")

        account = Account(email=email, passwordHash=self.hashPassword(password), displayName=displayName,
                          phoneNumber=phoneNumber)
        if profile == "Customer":
            account.customer = Customer(name=displayName, email=email, phone=phoneNumber)
        else:
            account.seller = Seller(contactName=displayName,
                                    businessContactName=(businessContactName or "").strip() or displayName)

        def action() -> Account:
            if self._accounts.findByEmail(email):
                raise RuleViolation("An account with this email already exists.")
            return self._accounts.save(account)
        return self._database.transaction(action)

    def signIn(self, email: str, password: str) -> Account:
        account = self._accounts.findByEmail((email or "").strip().lower())
        # Always compute one hash, so response time does not reveal which emails exist.
        valid = self._verify(password or "", account.passwordHash if account else self._unknownAccountHash)
        if account is None or not valid:
            raise AccessDenied("The email or password is incorrect.")
        if not account.isActive():
            raise AccessDenied("This account is suspended.")
        return account

    def currentAccount(self, accountId: int) -> Optional[Account]:
        account = self._accounts.findById(accountId)
        return account if account and account.isActive() else None

    def listAccounts(self, staffId: int) -> List[Account]:
        self._policy.staffMember(staffId, StaffRole.ADMINISTRATOR)
        return self._accounts.findAll()

    def setAccountStatus(self, staffId: int, accountId: int, status: str, reason: str) -> Account:
        if status not in AccountStatus.ALL:
            raise RuleViolation("Unknown account status.")

        def action() -> Account:
            staff, account = self._administer(staffId, accountId, reason)
            previous, account.status = account.status, status
            self._accounts.save(account)
            self._audit.record(utcNow(), f"Administrator, account {staff.account.accountId}", "Set account status",
                               "Account", accountId, previous, status, reason.strip())
            return account
        return self._database.transaction(action)

    def assignStaffRole(self, staffId: int, accountId: int, roleName: str, reason: str) -> Account:
        """Grant or change a staff role. An empty role removes staff access."""
        if roleName and roleName not in StaffRole.ALL:
            raise RuleViolation("Unknown staff role.")

        def action() -> Account:
            staff, account = self._administer(staffId, accountId, reason)
            current = account.staffAccount
            active = current is not None and current.status == AccountStatus.ACTIVE
            previous = current.roleName if active else None
            if roleName:
                if current is None:
                    current = account.staffAccount = StaffAccount()
                current.roleName, current.status = roleName, AccountStatus.ACTIVE
            elif current is not None:
                current.status = AccountStatus.SUSPENDED
            self._accounts.save(account)
            self._audit.record(utcNow(), f"Administrator, account {staff.account.accountId}", "Assign staff role",
                               "Account", accountId, previous, roleName or None, reason.strip())
            return account
        return self._database.transaction(action)

    def _administer(self, staffId: int, accountId: int, reason: str):
        staff = self._policy.staffMember(staffId, StaffRole.ADMINISTRATOR)
        account = self._accounts.findById(accountId)
        if account is None:
            raise NotFound("The account does not exist.")
        if account.accountId == staff.account.accountId:
            raise RuleViolation("You cannot change your own access.")
        if not (reason or "").strip():
            raise RuleViolation("Give a reason for this change.")
        return staff, account

    @classmethod
    def hashPassword(cls, password: str) -> str:
        salt = os.urandom(16)
        digest = hashlib.scrypt(password.encode(), salt=salt, **cls._SCRYPT)
        return "scrypt$" + base64.b64encode(salt).decode() + "$" + base64.b64encode(digest).decode()

    @classmethod
    def _verify(cls, password: str, stored: str) -> bool:
        _, salt, digest = stored.split("$")
        actual = hashlib.scrypt(password.encode(), salt=base64.b64decode(salt), **cls._SCRYPT)
        return hmac.compare_digest(actual, base64.b64decode(digest))
