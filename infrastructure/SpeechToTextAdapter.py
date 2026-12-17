from __future__ import annotations

import threading
from typing import Optional

from domain.errors import ServiceUnavailable


class SpeechToTextAdapter:
    """Whisper speech recognition running on this machine [11]. The language is detected."""

    def __init__(self, modelName: str = "small", modelCache: Optional[str] = None) -> None:
        self._modelName = modelName
        self._modelCache = modelCache
        self._model = None
        self._lock = threading.Lock()

    def transcribe(self, audioFile: str) -> str:
        try:
            with self._lock:  # one recording at a time keeps memory use bounded
                if self._model is None:
                    from faster_whisper import WhisperModel
                    self._model = WhisperModel(self._modelName, device="cpu", compute_type="int8",
                                               download_root=self._modelCache)
                segments, _ = self._model.transcribe(audioFile, beam_size=3, vad_filter=True)
                return " ".join(s.text.strip() for s in segments).strip()
        except Exception as error:
            raise ServiceUnavailable("Voice search is unavailable. Please type your search.") from error
