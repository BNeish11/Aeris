from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path
from typing import Any

from openpyxl import load_workbook


@dataclass
class WorkbookReport:
    path: str
    file_hash: str
    sheets: dict[str, int] = field(default_factory=dict)
    headers: dict[str, tuple[Any, ...]] = field(default_factory=dict)
    rows: list[dict[str, Any]] = field(default_factory=list)


def normalize_airport_code(value: Any) -> tuple[str | None, str | None]:
    if value is None:
        return None, None
    original = str(value).strip()
    if not original:
        return None, None
    upper = original.upper()
    if upper == "PHX":
        return "PHX", "case-normalized"
    if upper in {"MDM", "BOX"}:
        return None, "ambiguous-airport-code"
    return upper, None


def inspect_workbook(path: Path) -> WorkbookReport:
    digest = sha256(path.read_bytes()).hexdigest()
    report = WorkbookReport(str(path), digest)
    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        for worksheet in workbook.worksheets:
            rows = worksheet.iter_rows(values_only=True)
            header = tuple(next(rows, ()))
            report.headers[worksheet.title] = header
            count = 0
            for row_number, values in enumerate(rows, start=2):
                if not any(value is not None for value in values):
                    continue
                count += 1
                raw = {
                    str(header[index] or f"column_{index + 1}"): value
                    for index, value in enumerate(values)
                }
                report.rows.append(
                    {
                        "sheet_name": worksheet.title,
                        "row_number": row_number,
                        "raw_values": raw,
                    }
                )
            report.sheets[worksheet.title] = count
    finally:
        workbook.close()
    return report
