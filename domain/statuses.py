"""Permitted values of the status, role and kind attributes (Section 4.2.3)."""


class AccountStatus:
    ACTIVE = "Active"
    SUSPENDED = "Suspended"
    ALL = (ACTIVE, SUSPENDED)


class StaffRole:
    ADMINISTRATOR = "Administrator"
    SUPPORT = "Support Staff"
    MANAGER = "Manager"
    ALL = (ADMINISTRATOR, SUPPORT, MANAGER)


class ShopStatus:
    SUBMITTED = "Submitted"
    APPROVED = "Approved"
    RETURNED = "Returned"
    REJECTED = "Rejected"


class SaleStatus:
    """Used by Shop.saleStatus and ProductVariant.saleStatus."""
    ACTIVE = "Active"
    INACTIVE = "Inactive"
    SUSPENDED = "Suspended"


class ProductKind:
    PLANT = "Plant"
    BOOK = "Book"
    ELECTRONICS = "Electronics"
    FURNITURE = "Furniture"
    ALL = (PLANT, BOOK, ELECTRONICS, FURNITURE)


class RevisionStatus:
    DRAFT = "Draft"
    SUBMITTED = "Submitted"
    APPROVED = "Approved"
    RETURNED = "Returned"
    REJECTED = "Rejected"
    DECISIONS = (APPROVED, RETURNED, REJECTED)


class ReservationStatus:
    ACTIVE = "Active"
    CONFIRMED = "Confirmed"
    EXPIRED = "Expired"
    RELEASED = "Released"


class PaymentStatus:
    PENDING = "Pending"
    APPROVED = "Approved"
    DECLINED = "Declined"
    AMOUNT_MISMATCH = "AmountMismatch"
    CURRENCY_MISMATCH = "CurrencyMismatch"


class OrderStatus:
    CONFIRMED = "Confirmed"
    PROCESSING = "Processing"
    COMPLETED = "Completed"
    CANCELLED = "Cancelled"


class CaseStatus:
    OPEN = "Open"
    CANCELLATION_REQUESTED = "CancellationRequested"
    RESOLVED = "Resolved"
    REJECTED = "Rejected"
    CANCELLATION_ACCEPTED = "CancellationAccepted"
    UNDECIDED = (OPEN, CANCELLATION_REQUESTED)
