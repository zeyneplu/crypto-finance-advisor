"""Parse a bank-statement style CSV into expense rows.

Pure functions: no database or Flask, so the parsing rules are easy to test.
"""
import csv
import io
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal, InvalidOperation

MAX_ROWS = 5000

# Header aliases seen in common bank exports, matched case-insensitively.
COLUMN_ALIASES = {
    "date": {"date", "transaction date", "posted date", "booking date"},
    "description": {"description", "details", "payee", "memo", "merchant", "narrative"},
    "amount": {"amount", "value", "debit amount"},
    "category": {"category"},
}
DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y")  # ISO, and the UK/EU day-first style
_AMOUNT = re.compile(r"^([+-]?)\s*[£$€]?\s*(\d+(?:\.\d{1,2})?)$")


class ImportFileError(ValueError):
    """The file as a whole cannot be used."""


@dataclass
class ParsedRow:
    date: str
    description: str
    amount_cents: int  # signed, as it appears in the file
    category: str | None


@dataclass
class ParseResult:
    rows: list[ParsedRow] = field(default_factory=list)
    errors: dict[str, str] = field(default_factory=dict)  # spreadsheet line number -> message


def _map_columns(header: list[str]) -> dict[str, int]:
    found = {}
    for index, name in enumerate(header):
        key = name.strip().lower()
        for column, aliases in COLUMN_ALIASES.items():
            if key in aliases and column not in found:
                found[column] = index
    missing = [c for c in ("date", "description", "amount") if c not in found]
    if missing:
        raise ImportFileError(f"missing column(s): {', '.join(missing)}")
    return found


def parse_date(text: str) -> str | None:
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(text.strip(), fmt).date().isoformat()
        except ValueError:
            continue
    return None


def parse_amount_cents(text: str) -> int | None:
    match = _AMOUNT.match(text.strip())
    if not match:
        return None
    try:
        cents = int(Decimal(match.group(2)) * 100)
    except InvalidOperation:
        return None
    return -cents if match.group(1) == "-" else cents


def parse_csv(data: bytes) -> ParseResult:
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ImportFileError("file must be UTF-8 encoded CSV") from None
    reader = csv.reader(io.StringIO(text))
    header = next(reader, None)
    if not header:
        raise ImportFileError("file is empty")
    columns = _map_columns(header)

    result = ParseResult()
    for line_no, cells in enumerate(reader, start=2):
        if not any(cell.strip() for cell in cells):
            continue  # blank line
        if len(result.rows) + len(result.errors) >= MAX_ROWS:
            raise ImportFileError(f"file has more than {MAX_ROWS} rows")

        def cell(column):
            index = columns.get(column)
            return cells[index].strip() if index is not None and index < len(cells) else ""

        problems = []
        date = parse_date(cell("date"))
        if date is None:
            problems.append("date must be YYYY-MM-DD or DD/MM/YYYY")
        description = cell("description")
        if not description:
            problems.append("description is empty")
        elif len(description) > 200:
            problems.append("description is longer than 200 characters")
        amount = parse_amount_cents(cell("amount"))
        if amount is None:
            problems.append("amount must be a number with at most 2 decimals")
        elif amount == 0 or abs(amount) > 100_000_000_000:
            problems.append("amount must be non-zero and below 1,000,000,000")
        if problems:
            result.errors[str(line_no)] = "; ".join(problems)
            continue
        category = cell("category").lower()[:50] or None
        result.rows.append(ParsedRow(date, description, amount, category))

    if not result.rows and not result.errors:
        raise ImportFileError("file has no data rows")
    return result


def split_income(rows: list[ParsedRow]) -> tuple[list[ParsedRow], int]:
    """Return (expense rows with positive amounts, number of income rows skipped).

    If the file mixes signs, negative amounts are spending (the usual bank
    convention) and positive ones are income or refunds, which are skipped.
    If every amount has the same sign, every row is spending.
    """
    has_negative = any(r.amount_cents < 0 for r in rows)
    has_positive = any(r.amount_cents > 0 for r in rows)
    if has_negative and has_positive:
        kept = [r for r in rows if r.amount_cents < 0]
    else:
        kept = list(rows)
    expenses = [ParsedRow(r.date, r.description, abs(r.amount_cents), r.category) for r in kept]
    return expenses, len(rows) - len(kept)


def drop_duplicates(rows: list[ParsedRow], existing: Counter) -> tuple[list[ParsedRow], int]:
    """Skip as many copies of each (date, description, amount) as already exist."""
    remaining = Counter(existing)
    kept, skipped = [], 0
    for row in rows:
        key = (row.date, row.description, row.amount_cents)
        if remaining[key] > 0:
            remaining[key] -= 1
            skipped += 1
        else:
            kept.append(row)
    return kept, skipped
