from __future__ import annotations

from typing import Any, Dict, List, Optional

from domain.Account import Account
from domain.Customer import Customer
from domain.Seller import Seller
from domain.StaffAccount import StaffAccount
from infrastructure.Database import Database


class AccountRepository:
    """Persist an Account together with its Customer, Seller and StaffAccount profiles."""

    def __init__(self, database: Database) -> None:
        self._database = database

    def findById(self, accountId: int) -> Optional[Account]:
        return self._load("accountId = ?", accountId)

    def findByEmail(self, email: str) -> Optional[Account]:
        return self._load("email = ?", email)

    def findCustomer(self, customerId: int) -> Optional[Customer]:
        account = self._load("accountId = (SELECT accountId FROM Customer WHERE customerId = ?)", customerId)
        return account.customer if account else None

    def findSeller(self, sellerId: int) -> Optional[Seller]:
        account = self._load("accountId = (SELECT accountId FROM Seller WHERE sellerId = ?)", sellerId)
        return account.seller if account else None

    def findAll(self) -> List[Account]:
        return [self._build(row) for row in self._database.query("SELECT * FROM Account ORDER BY accountId")]

    def save(self, account: Account) -> Account:
        store = self._database.store
        account.accountId = store("Account", "accountId", account.accountId, {
            "email": account.email, "passwordHash": account.passwordHash,
            "displayName": account.displayName, "phoneNumber": account.phoneNumber,
            "status": account.status})
        if account.customer is not None:
            c = account.customer
            c.account = account
            c.customerId = store("Customer", "customerId", c.customerId, {
                "accountId": account.accountId, "name": c.name, "email": c.email, "phone": c.phone,
                "defaultAddress": c.defaultAddress, "status": c.status})
        if account.seller is not None:
            s = account.seller
            s.account = account
            s.sellerId = store("Seller", "sellerId", s.sellerId, {
                "accountId": account.accountId, "businessContactName": s.businessContactName,
                "contactName": s.contactName, "status": s.status})
        if account.staffAccount is not None:
            staff = account.staffAccount
            staff.account = account
            staff.staffAccountId = store("StaffAccount", "staffAccountId", staff.staffAccountId, {
                "accountId": account.accountId, "roleName": staff.roleName, "status": staff.status})
        return account

    def _load(self, condition: str, value: object) -> Optional[Account]:
        row = self._database.queryOne(f"SELECT * FROM Account WHERE {condition}", (value,))
        return self._build(row) if row else None

    def _build(self, row: Dict[str, Any]) -> Account:
        account = Account(**row)
        for table, attribute, kind in (("Customer", "customer", Customer), ("Seller", "seller", Seller),
                                       ("StaffAccount", "staffAccount", StaffAccount)):
            profile = self._database.queryOne(f"SELECT * FROM {table} WHERE accountId = ?", (account.accountId,))
            if profile:
                profile.pop("accountId")
                setattr(account, attribute, kind(**profile, account=account))
        return account
