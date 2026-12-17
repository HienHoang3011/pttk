from __future__ import annotations

from application.service.ReportQuery import ReportQuery
from application.service.ReportResult import ReportResult
from application.service.ReportingService import ReportingService


class ReportController:
    """Managers report on the marketplace and sellers on their own shop."""

    def __init__(self, service: ReportingService) -> None:
        self._service = service

    def viewReport(self, staffId: int, query: ReportQuery) -> ReportResult:
        return self._service.buildReport(staffId, query)

    def exportReport(self, staffId: int, query: ReportQuery) -> str:
        return self._service.exportReport(staffId, query)

    def viewShopReport(self, sellerId: int, query: ReportQuery) -> ReportResult:
        return self._service.buildShopReport(sellerId, query)
