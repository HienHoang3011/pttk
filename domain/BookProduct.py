from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar, List, Optional

from domain.Product import Product


@dataclass(eq=False)
class BookProduct(Product):
    isbn: Optional[str] = None
    author: Optional[str] = None
    publisher: Optional[str] = None
    pageCount: Optional[int] = None
    language: Optional[str] = None
    edition: Optional[str] = None

    KIND_FIELDS: ClassVar = {
        "isbn": ("ISBN", str, False),
        "author": ("Author", str, True),
        "publisher": ("Publisher", str, True),
        "pageCount": ("Pages", int, False),
        "language": ("Language", str, True),
        "edition": ("Edition", str, True),
    }

    def specifications(self) -> List[str]:
        return self._facts(("ISBN", self.isbn, ""), ("Author", self.author, ""),
                           ("Publisher", self.publisher, ""), ("Pages", self.pageCount, ""),
                           ("Language", self.language, ""), ("Edition", self.edition, ""))
