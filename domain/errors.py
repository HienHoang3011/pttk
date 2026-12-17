"""Business failures raised by the domain and application layers."""


class MarketplaceError(Exception):
    """Base class. The message is safe to show to the caller."""


class RuleViolation(MarketplaceError):
    """A business rule or a state transition rejected the request."""


class AccessDenied(MarketplaceError):
    """The caller does not hold the role or own the record (BR11)."""


class NotFound(MarketplaceError):
    """The requested record does not exist or is not visible to the caller."""


class ServiceUnavailable(MarketplaceError):
    """An external component could not answer. The caller may retry."""
