from __future__ import annotations

import re
from dataclasses import replace
from typing import Dict, List, Optional

from application.service.ParsedQuery import ParsedQuery
from application.service.text import plain, tokens

_PRICE = r"(\d+(?:[.,]\d{3})*(?:[.,]\d+)?)\s*(k|nghin|ngan|m|tr|trieu|million)?\b\s*(?:vnd|dong|d\b)?"
_MAXIMUM = re.compile(r"\b(?:under|below|less than|up to|max|duoi|toi da|khong qua)\s+" + _PRICE)
_MINIMUM = re.compile(r"\b(?:over|above|more than|at least|min|tren|it nhat)\s+" + _PRICE)


class QueryUnderstanding:
    """Turn the typed or confirmed text into search terms. Chosen filters always win."""

    def __init__(self, aliasTable: Optional[Dict[str, str]] = None) -> None:
        self.aliasTable = DEFAULT_ALIASES if aliasTable is None else aliasTable

    def parse(self, text: str, filters: ParsedQuery) -> ParsedQuery:
        words = plain(text)
        maximum, words = self._price(_MAXIMUM, words)
        minimum, words = self._price(_MINIMUM, words)
        return replace(filters, keywords=self.expand(words),
                       minPrice=filters.minPrice if filters.minPrice is not None else minimum,
                       maxPrice=filters.maxPrice if filters.maxPrice is not None else maximum)

    def expand(self, text: str) -> List[str]:
        """Terms of the text plus the catalogue words for each known alias."""
        words = " " + " ".join(re.findall(r"[a-z0-9]+", plain(text))) + " "
        terms = tokens(words)
        for phrase, meaning in self.aliasTable.items():
            if f" {phrase} " in words:
                terms += tokens(meaning)
        return list(dict.fromkeys(terms))

    def describe(self, text: str) -> str:
        """Wording for the English image-text encoder. Vietnamese text becomes its known catalogue words.

        The result is empty when no word is known, because the encoder would only return noise.
        """
        if plain(text) == text.casefold():
            return text
        words = " " + " ".join(re.findall(r"[a-z0-9]+", plain(text))) + " "
        meanings = []
        for phrase in sorted(self.aliasTable, key=len, reverse=True):
            if f" {phrase} " in words:
                meanings.append((words.index(f" {phrase} "), self.aliasTable[phrase]))
                words = words.replace(f" {phrase} ", " " + "_" * len(phrase) + " ")
        return " ".join(meaning for _, meaning in sorted(meanings))

    @staticmethod
    def _price(pattern: "re.Pattern[str]", words: str):
        match = pattern.search(words)
        if not match:
            return None, words
        number, unit = match.groups()
        if unit in ("k", "nghin", "ngan"):
            value = float(number.replace(",", ".")) * 1_000
        elif unit:
            value = float(number.replace(",", ".")) * 1_000_000
        else:
            value = float(re.sub(r"[.,]", "", number))
            if value < 1_000:  # "under 90 cm" is a size, not a price in dong
                return None, words
        return value, words[:match.start()] + " " + words[match.end():]


#: Accent-free customer wording -> catalogue wording. It closes common vocabulary gaps and lets
#: Vietnamese queries reach English listings.
DEFAULT_ALIASES: Dict[str, str] = {
    "cay": "plant", "cay canh": "indoor plant", "cay treo": "hanging plant", "chau": "pot",
    "dark": "low light", "dim": "low light", "north facing": "low light", "bedroom": "indoor",
    "thieu sang": "low light", "it anh sang": "low light", "anh sang": "light", "nang": "light sun",
    "tuoi": "watering", "tuoi nuoc": "watering water", "water": "watering", "de cham": "easy",
    "beginner": "easy", "cham soc": "care",
    "sach": "book", "tieu thuyet": "novel fiction", "truyen": "novel fiction", "tac gia": "author",
    "lap trinh": "programming software", "coding": "programming software", "bia cung": "hardcover",
    "bia mem": "paperback", "tieng viet": "vietnamese", "tieng anh": "english", "trang": "pages",
    "dien tu": "electronics", "tai nghe": "headphones", "earphones": "headphones earbuds",
    "ban phim": "keyboard", "sac": "charger", "cu sac": "charger", "laptop": "usb-c laptop",
    "chong on": "noise cancelling", "bao hanh": "warranty", "tuong thich": "compatibility",
    "compatible": "compatibility", "work with": "compatibility",
    "noi that": "furniture", "ban hoc": "desk", "ban lam viec": "desk", "ban viet": "desk",
    "ghe": "chair", "ke sach": "bookshelf shelf", "tu sach": "bookshelf shelf", "ke": "shelf",
    "studio": "compact", "small": "compact", "nho": "compact", "go soi": "oak", "go": "wood",
    "lap rap": "assembly", "assemble": "assembly", "assembled": "assembly", "tools": "assembly tool",
    "dung cu": "assembly tool", "kich thuoc": "width depth height", "size": "width depth height",
    "wide": "width", "tall": "height", "chat lieu": "material", "den": "lamp", "den ban": "desk lamp",
    "xuong rong": "cactus", "sen da": "succulent", "duong xi": "fern", "cay co": "palm", "lan": "orchid",
    "hoa lan": "orchid", "nha dam": "aloe", "nau an": "cooking recipes", "sach nau an": "cooking recipes book",
    "banh mi": "bread", "kinh te": "economics", "mang may tinh": "computer networks", "thieu nhi": "children picture",
    "loa": "speaker", "micro": "microphone", "chuot": "mouse", "khong day": "wireless", "man hinh": "monitor",
    "sac du phong": "power bank", "pin du phong": "power bank", "dong ho": "watch", "may tinh bang": "tablet",
    "ghe sofa": "sofa", "ghe banh": "armchair", "ghe dau": "stool", "ghe dai": "bench", "ban an": "dining table",
    "ban tron": "round table", "tu quan ao": "wardrobe", "tu dau giuong": "night table", "moc ao": "coat rack",
    "cay treo do": "coat rack", "ke tivi": "media cabinet", "ke tv": "media cabinet", "couch": "sofa",
}
