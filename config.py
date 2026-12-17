"""Settings from environment variables or a local .env file."""

from __future__ import annotations

import os
import secrets
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def loadEnvFile(path: Path = ROOT / ".env") -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        name, separator, value = line.partition("=")
        if separator and not name.strip().startswith("#"):
            os.environ.setdefault(name.strip(), value.strip().strip("\"'"))


@dataclass
class Config:
    databasePath: str = str(ROOT / "var" / "northfield.db")
    imageRoot: str = str(ROOT / "data" / "images")
    guideRoot: str = str(ROOT / "data" / "guides")
    modelCache: str = str(ROOT / "var" / "models")
    exportFolder: str = str(ROOT / "var" / "reports")
    geminiApiKey: str = ""
    geminiModel: str = "gemini-3.8-flash"
    whisperModel: str = "small"
    holdMinutes: float = 15
    # A new secret per run is enough for the sandbox. A real provider issues a fixed one.
    paymentSecret: str = field(default_factory=lambda: secrets.token_hex(32))

    @classmethod
    def fromEnvironment(cls) -> "Config":
        loadEnvFile()
        names = {"databasePath": "NORTHFIELD_DB", "geminiApiKey": "GEMINI_API_KEY",
                 "geminiModel": "GEMINI_MODEL", "whisperModel": "WHISPER_MODEL",
                 "holdMinutes": "HOLD_MINUTES", "paymentSecret": "PAYMENT_SECRET"}
        values = {attribute: os.environ[name] for attribute, name in names.items() if os.environ.get(name)}
        if "holdMinutes" in values:
            values["holdMinutes"] = float(values["holdMinutes"])
        return cls(**values)
