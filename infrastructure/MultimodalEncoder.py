from __future__ import annotations

import threading
from pathlib import Path
from typing import List, Optional

from domain.Product import Product
from domain.errors import ServiceUnavailable


class MultimodalEncoder:
    """CLIP ViT-B/32 encoders running on this machine [12]. No key and no network call per query.

    The model files are downloaded once, on first use.
    """

    TEXT_MODEL = "Qdrant/clip-ViT-B-32-text"
    IMAGE_MODEL = "Qdrant/clip-ViT-B-32-vision"

    def __init__(self, imageRoot: str, modelCache: Optional[str] = None) -> None:
        self.imageRoot = imageRoot
        self._modelCache = modelCache
        self._lock = threading.Lock()
        self._text = self._image = None

    def fit(self, products: List[Product]) -> None:
        """Load the pre-trained encoders. They need no training on Northfield data."""
        with self._lock:
            if self._text is not None:
                return
            try:
                from fastembed import ImageEmbedding, TextEmbedding
                self._image = ImageEmbedding(self.IMAGE_MODEL, cache_dir=self._modelCache)
                self._text = TextEmbedding(self.TEXT_MODEL, cache_dir=self._modelCache)
            except Exception as error:
                raise ServiceUnavailable("The search encoders could not be loaded.") from error

    def encodeText(self, text: str) -> List[float]:
        return self._encode(self._text, text, "Semantic search is not ready.")

    def encodeImage(self, imageFile: str) -> List[float]:
        """Accept an absolute path, or a reference relative to imageRoot."""
        return self._encode(self._image, str(Path(self.imageRoot) / imageFile), "Image search is not ready.")

    @staticmethod
    def _encode(model, value: str, message: str) -> List[float]:
        if model is None:
            raise ServiceUnavailable(message)
        try:
            return [float(x) for x in next(iter(model.embed([value])))]
        except Exception as error:
            raise ServiceUnavailable("The input could not be processed.") from error
