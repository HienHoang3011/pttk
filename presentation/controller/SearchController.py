from __future__ import annotations

from typing import List, Optional

from application.service.ParsedQuery import ParsedQuery
from application.service.SearchResult import SearchResult
from application.service.SearchService import SearchService
from domain.Category import Category
from domain.Product import Product


class SearchController:
    """Let the customer review a voice transcript and submit it through searchText."""

    def __init__(self, service: SearchService) -> None:
        self._service = service

    def searchText(self, text: str, filters: ParsedQuery) -> SearchResult:
        return self._service.searchText(text, filters)

    def searchImage(self, imageFile: str, filters: ParsedQuery) -> SearchResult:
        return self._service.searchImage(imageFile, filters)

    def transcribeVoice(self, audioFile: str) -> str:
        return self._service.transcribe(audioFile)

    def viewProduct(self, productId: int) -> Optional[Product]:
        return self._service.viewProduct(productId)

    def listCategories(self) -> List[Category]:
        return self._service.listCategories()
