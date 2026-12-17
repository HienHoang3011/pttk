from __future__ import annotations

from typing import Optional

from domain.Customer import Customer
from domain.Seller import Seller
from domain.Shop import Shop
from domain.StaffAccount import StaffAccount
from domain.errors import AccessDenied
from domain.statuses import AccountStatus
from infrastructure.AccountRepository import AccountRepository
from infrastructure.ShopRepository import ShopRepository
from infrastructure.StaffAccountRepository import StaffAccountRepository


class AccessPolicy:
    """Check the actor on every protected operation (FR22, BR11)."""

    def __init__(self, accounts: AccountRepository, staff: StaffAccountRepository, shops: ShopRepository) -> None:
        self._accounts = accounts
        self._staff = staff
        self._shops = shops

    def customer(self, customerId: Optional[int]) -> Customer:
        customer = self._accounts.findCustomer(customerId) if customerId else None
        if customer is None or not customer.isActive() or not customer.account.isActive():
            raise AccessDenied("Sign in with an active customer account.")
        return customer

    def seller(self, sellerId: Optional[int]) -> Seller:
        seller = self._accounts.findSeller(sellerId) if sellerId else None
        if seller is None or seller.status != AccountStatus.ACTIVE or not seller.account.isActive():
            raise AccessDenied("Sign in with an active seller account.")
        return seller

    def shopOf(self, sellerId: Optional[int]) -> Shop:
        shop = self._shops.findBySeller(self.seller(sellerId).sellerId)
        if shop is None:
            raise AccessDenied("Register a shop first.")
        return shop

    def staffMember(self, staffId: Optional[int], role: str) -> StaffAccount:
        staff = self._staff.findById(staffId) if staffId else None
        if staff is None or staff.status != AccountStatus.ACTIVE or not staff.account.isActive() \
                or staff.roleName != role:
            raise AccessDenied(f"This action needs the {role} role.")
        return staff
