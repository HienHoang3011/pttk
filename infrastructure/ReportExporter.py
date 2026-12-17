from __future__ import annotations

import csv
from pathlib import Path
from typing import List


class ReportExporter:
    def writeCsv(self, outPath: str, columns: List[str], values: List[str]) -> str:
        """Write the values row by row under the columns and return the file path."""
        width = len(columns)
        if len(values) % width:
            raise ValueError("The values do not fill complete rows.")
        path = Path(outPath)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", newline="", encoding="utf-8-sig") as stream:
            writer = csv.writer(stream)
            writer.writerow(columns)
            for start in range(0, len(values), width):
                writer.writerow([self._safe(v) for v in values[start:start + width]])
        return str(path)

    @staticmethod
    def _safe(value: str) -> str:
        """Stop a spreadsheet from running a cell as a formula."""
        return "'" + value if value[:1] in ("=", "+", "-", "@", "\t") else value
