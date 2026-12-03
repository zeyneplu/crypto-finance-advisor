"""Expense CRUD API. Amounts are stored as integer cents to avoid float drift."""
from collections import Counter
from datetime import date
from decimal import Decimal

from flask import Blueprint, current_app, jsonify, request

from . import importer
from .db import get_db

bp = Blueprint("expenses", __name__, url_prefix="/api/expenses")

FIELDS = ("description", "amount", "category", "date")
MAX_DESCRIPTION = 200
MAX_CATEGORY = 50
MAX_AMOUNT = Decimal("1000000000")


class BadBody(Exception):
    pass


def _json_object() -> dict:
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        raise BadBody
    return body


def _check_description(value):
    if not isinstance(value, str) or not value.strip():
        return None, "must be a non-empty string"
    value = value.strip()
    if len(value) > MAX_DESCRIPTION:
        return None, f"must be at most {MAX_DESCRIPTION} characters"
    return value, None


def _check_amount(value):
    # bool is a subclass of int, so exclude it explicitly.
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None, "must be a number"
    try:
        amount = Decimal(str(value))
    except ArithmeticError:
        return None, "must be a number"
    if not amount.is_finite() or amount <= 0:
        return None, "must be greater than 0"
    if amount > MAX_AMOUNT:
        return None, "is too large"
    cents = amount * 100
    if cents != cents.to_integral_value():
        return None, "must have at most 2 decimal places"
    return int(cents), None


def _check_category(value):
    if value is None:
        return None, None
    if not isinstance(value, str):
        return None, "must be a string or null"
    value = value.strip().lower()
    if len(value) > MAX_CATEGORY:
        return None, f"must be at most {MAX_CATEGORY} characters"
    return value or None, None


def _check_date(value):
    if not isinstance(value, str):
        return None, "must be a YYYY-MM-DD string"
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        return None, "must be a valid YYYY-MM-DD date"
    if value != parsed.isoformat():
        return None, "must be a valid YYYY-MM-DD date"
    return value, None


CHECKS = {
    "description": ("description", _check_description),
    "amount": ("amount_cents", _check_amount),
    "category": ("category", _check_category),
    "date": ("date", _check_date),
}


def validate(body: dict, *, partial: bool) -> tuple[dict, dict]:
    """Return (column values, errors by field). With partial=True only given fields are checked."""
    values, errors = {}, {}
    for key in body:
        if key not in FIELDS:
            errors[key] = "unknown field"
    for field, (column, check) in CHECKS.items():
        if field not in body:
            if not partial and field in ("description", "amount"):
                errors[field] = "is required"
            continue
        value, error = check(body[field])
        if error:
            errors[field] = error
        else:
            values[column] = value
    return values, errors


def _to_json(row) -> dict:
    return {
        "id": row["id"],
        "description": row["description"],
        "amount": row["amount_cents"] / 100,
        "category": row["category"],
        "category_source": row["category_source"],
        "date": row["date"],
        "created_at": row["created_at"],
    }


def _fetch(expense_id: int):
    return get_db().execute("SELECT * FROM expenses WHERE id = ?", (expense_id,)).fetchone()


@bp.errorhandler(BadBody)
def _bad_body(_err):
    return jsonify(error="request body must be a JSON object"), 400


def _not_found():
    return jsonify(error="expense not found"), 404


@bp.get("")
def list_expenses():
    rows = get_db().execute("SELECT * FROM expenses ORDER BY date DESC, id DESC").fetchall()
    return jsonify(expenses=[_to_json(r) for r in rows])


@bp.post("")
def create_expense():
    values, errors = validate(_json_object(), partial=False)
    if errors:
        return jsonify(errors=errors), 400
    values.setdefault("date", date.today().isoformat())
    if values.get("category"):
        values["category_source"] = "user"
    else:
        values["category"], _ = _categorizer().predict(values["description"])
        values["category_source"] = "auto"
    db = get_db()
    cur = db.execute(
        "INSERT INTO expenses (description, amount_cents, category, category_source, date) "
        "VALUES (:description, :amount_cents, :category, :category_source, :date)",
        values,
    )
    db.commit()
    return jsonify(_to_json(_fetch(cur.lastrowid))), 201


def _categorizer():
    return current_app.extensions["categorizer"]


@bp.post("/classify")
def classify_expense():
    body = _json_object()
    description, error = _check_description(body.get("description"))
    if error:
        return jsonify(errors={"description": error}), 400
    category, confidence = _categorizer().predict(description)
    return jsonify(category=category, confidence=confidence)


@bp.post("/import")
def import_expenses():
    upload = request.files.get("file")
    if upload is None:
        return jsonify(error='send the CSV as a multipart form field named "file"'), 400
    try:
        parsed = importer.parse_csv(upload.read())
    except importer.ImportFileError as err:
        return jsonify(error=str(err)), 400
    if parsed.errors:
        return jsonify(error="no rows were imported; fix these lines", row_errors=parsed.errors), 400

    rows, skipped_income = importer.split_income(parsed.rows)
    db = get_db()
    existing = Counter(
        (r["date"], r["description"], r["amount_cents"])
        for r in db.execute("SELECT date, description, amount_cents FROM expenses")
    )
    rows, skipped_duplicates = importer.drop_duplicates(rows, existing)

    categorizer = _categorizer()
    records = []
    for row in rows:
        if row.category:
            category, source = row.category, "user"
        else:
            (category, _), source = categorizer.predict(row.description), "auto"
        records.append((row.description, row.amount_cents, category, source, row.date))
    with db:  # one transaction: all rows or none
        db.executemany(
            "INSERT INTO expenses (description, amount_cents, category, category_source, date) "
            "VALUES (?, ?, ?, ?, ?)",
            records,
        )
    return (
        jsonify(
            imported=len(records),
            skipped_income=skipped_income,
            skipped_duplicates=skipped_duplicates,
        ),
        201,
    )


def _range_arg(name):
    value = request.args.get(name)
    if value is None:
        return None, None
    checked, error = _check_date(value)
    return checked, (f"{name} {error}" if error else None)


def _cents(value):
    return round(value / 100, 2)


@bp.get("/summary")
def summary():
    start, error_from = _range_arg("from")
    end, error_to = _range_arg("to")
    if error_from or error_to:
        return jsonify(error=error_from or error_to), 400
    if start and end and start > end:
        return jsonify(error="from must not be after to"), 400

    where, params = [], []
    if start:
        where.append("date >= ?")
        params.append(start)
    if end:
        where.append("date <= ?")
        params.append(end)
    clause = f"WHERE {' AND '.join(where)}" if where else ""
    db = get_db()
    total, count = db.execute(
        f"SELECT COALESCE(SUM(amount_cents), 0), COUNT(*) FROM expenses {clause}", params
    ).fetchone()
    by_category = db.execute(
        f"SELECT COALESCE(category, 'uncategorised') AS category, SUM(amount_cents) AS cents, "
        f"COUNT(*) AS n FROM expenses {clause} GROUP BY 1 ORDER BY cents DESC, category",
        params,
    ).fetchall()
    by_month = db.execute(
        f"SELECT substr(date, 1, 7) AS month, SUM(amount_cents) AS cents, COUNT(*) AS n "
        f"FROM expenses {clause} GROUP BY 1 ORDER BY 1",
        params,
    ).fetchall()
    return jsonify(
        {
            "from": start,
            "to": end,
            "total": _cents(total),
            "count": count,
            "by_category": [
                {"category": r["category"], "total": _cents(r["cents"]), "count": r["n"]} for r in by_category
            ],
            "by_month": [{"month": r["month"], "total": _cents(r["cents"]), "count": r["n"]} for r in by_month],
        }
    )


@bp.get("/<int:expense_id>")
def get_expense(expense_id):
    row = _fetch(expense_id)
    return jsonify(_to_json(row)) if row else _not_found()


@bp.put("/<int:expense_id>")
def update_expense(expense_id):
    body = _json_object()
    if _fetch(expense_id) is None:
        return _not_found()
    values, errors = validate(body, partial=True)
    if errors:
        return jsonify(errors=errors), 400
    if not values:
        return jsonify(error="no fields to update"), 400
    if "category" in values:
        values["category_source"] = "user" if values["category"] else None
    # Column names come from CHECKS (plus category_source), never from the request.
    assignments = ", ".join(f"{column} = :{column}" for column in values)
    db = get_db()
    db.execute(f"UPDATE expenses SET {assignments} WHERE id = :id", {**values, "id": expense_id})
    db.commit()
    return jsonify(_to_json(_fetch(expense_id)))


@bp.delete("/<int:expense_id>")
def delete_expense(expense_id):
    db = get_db()
    cur = db.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
    db.commit()
    return ("", 204) if cur.rowcount else _not_found()
