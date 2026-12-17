"""Text normalisation shared by query understanding, search and guidance."""

import re
import unicodedata
from typing import List

STOP_WORDS = frozenset("a an and any are as at be can do does for from how i in is it me my need of on or "
                       "that the this to want what which will with you your "
                       "cho co cua duoc la mot nay nhu nao the toi va voi".split())


def plain(text: str) -> str:
    """Lower-case text without accents, so "Cây" and "cay" compare equal."""
    text = unicodedata.normalize("NFD", (text or "").casefold().replace("đ", "d"))
    return "".join(c for c in text if not unicodedata.combining(c))


def tokens(text: str) -> List[str]:
    words = re.findall(r"[a-z0-9]+", plain(text))
    return [_stem(w) for w in words if w not in STOP_WORDS]


def _stem(word: str) -> str:
    """Join simple English plurals. Codes that contain digits stay exact."""
    if len(word) > 3 and word.isalpha() and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word
