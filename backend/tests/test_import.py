"""CSV import of bank-statement style files (step 4)."""
import io

import pytest


def upload(client, text, filename="statement.csv"):
    data = {"file": (io.BytesIO(text.encode("utf-8")), filename)}
    return client.post("/api/expenses/import", data=data, content_type="multipart/form-data")


def listed(client):
    return client.get("/api/expenses").get_json()["expenses"]


def test_imports_rows_and_categorises_them(client):
    res = upload(
        client,
        "date,description,amount\n"
        "2026-11-02,Electricity bill,45.10\n"
        "2026-11-03,Uber ride to the office,12.00\n",
    )
    assert res.status_code == 201
    body = res.get_json()
    assert body["imported"] == 2
    rows = sorted(listed(client), key=lambda e: e["date"])
    assert [(e["date"], e["description"], e["amount"], e["category"], e["category_source"]) for e in rows] == [
        ("2026-11-02", "Electricity bill", 45.1, "utilities", "auto"),
        ("2026-11-03", "Uber ride to the office", 12.0, "transport", "auto"),
    ]


def test_category_column_is_used_when_filled(client):
    upload(client, "date,description,amount,category\n2026-11-02,Uber ride,12,Work\n2026-11-03,Netflix,9.99,\n")
    rows = {e["description"]: e for e in listed(client)}
    assert (rows["Uber ride"]["category"], rows["Uber ride"]["category_source"]) == ("work", "user")
    assert (rows["Netflix"]["category"], rows["Netflix"]["category_source"]) == ("subscriptions", "auto")


def test_bank_style_headers_and_formats_are_understood(client):
    # Typical UK bank export: capitalised aliases, DD/MM/YYYY, currency symbol, BOM.
    text = "﻿Transaction Date,Details,Amount\n02/11/2026,Netflix,£9.99\n"
    res = upload(client, text)
    assert res.status_code == 201, res.get_json()
    (row,) = listed(client)
    assert (row["date"], row["description"], row["amount"]) == ("2026-11-02", "Netflix", 9.99)


def test_negative_amounts_are_expenses_and_positive_ones_are_skipped_as_income(client):
    res = upload(
        client,
        "date,description,amount\n"
        "2026-11-01,Salary,1500.00\n"
        "2026-11-02,Netflix,-9.99\n"
        "2026-11-03,Refund from shop,20.00\n"
        "2026-11-04,Bus ticket,-2.50\n",
    )
    body = res.get_json()
    assert (body["imported"], body["skipped_income"]) == (2, 2)
    assert sorted((e["description"], e["amount"]) for e in listed(client)) == [("Bus ticket", 2.5), ("Netflix", 9.99)]


def test_reimporting_the_same_file_adds_nothing(client):
    text = "date,description,amount\n2026-11-02,Coffee,3.20\n2026-11-02,Coffee,3.20\n"
    assert upload(client, text).get_json()["imported"] == 2
    again = upload(client, text).get_json()
    assert (again["imported"], again["skipped_duplicates"]) == (0, 2)
    assert len(listed(client)) == 2


def test_duplicate_check_counts_identical_rows(client):
    # One coffee already entered by hand; the statement has two that day.
    client.post("/api/expenses", json={"description": "Coffee", "amount": 3.2, "date": "2026-11-02"})
    body = upload(client, "date,description,amount\n2026-11-02,Coffee,3.20\n2026-11-02,Coffee,3.20\n").get_json()
    assert (body["imported"], body["skipped_duplicates"]) == (1, 1)
    assert len(listed(client)) == 2


def test_any_invalid_row_rejects_the_whole_file(client):
    res = upload(
        client,
        "date,description,amount\n"
        "2026-11-02,Coffee,3.20\n"
        "2026-13-01,Bad month,4\n"
        "2026-11-03,,5\n"
        "2026-11-04,Zero,0\n"
        "2026-11-05,Words,abc\n",
    )
    assert res.status_code == 400
    errors = res.get_json()["row_errors"]
    # Line numbers count the header as line 1, as a spreadsheet shows them.
    assert sorted(errors) == ["3", "4", "5", "6"]
    assert "date" in errors["3"] and "description" in errors["4"]
    assert "amount" in errors["5"] and "amount" in errors["6"]
    assert listed(client) == []


@pytest.mark.parametrize(
    "text",
    [
        "",
        "date,amount\n2026-11-02,3\n",  # no description column
        "description,amount\nCoffee,3\n",  # no date column
        "date,description\n2026-11-02,Coffee\n",  # no amount column
        "date,description,amount\n",  # header only
    ],
)
def test_unusable_files_are_rejected(client, text):
    res = upload(client, text)
    assert res.status_code == 400
    assert "error" in res.get_json()
    assert listed(client) == []


def test_missing_file_field_is_400(client):
    res = client.post("/api/expenses/import", data={}, content_type="multipart/form-data")
    assert res.status_code == 400


def test_non_utf8_file_is_400(client):
    data = {"file": (io.BytesIO(b"date,description,amount\n2026-11-02,Caf\xe9,3\n"), "s.csv")}
    res = client.post("/api/expenses/import", data=data, content_type="multipart/form-data")
    assert res.status_code == 400


def test_too_many_rows_is_400(client):
    text = "date,description,amount\n" + "2026-11-02,Coffee,1\n" * 5001
    res = upload(client, text)
    assert res.status_code == 400
    assert listed(client) == []


def test_oversized_upload_is_413(client):
    text = "date,description,amount\n" + ("2026-11-02," + "x" * 150 + ",1\n") * 8000  # ~1.3 MB
    # Pre-built multipart bytes: the test client would otherwise spool a body
    # this big to a temp file that it never closes when the app answers 413.
    body = (
        b"--B\r\nContent-Disposition: form-data; name=\"file\"; filename=\"s.csv\"\r\n"
        b"Content-Type: text/csv\r\n\r\n" + text.encode() + b"\r\n--B--\r\n"
    )
    res = client.post("/api/expenses/import", data=body, content_type="multipart/form-data; boundary=B")
    assert res.status_code == 413
    assert "error" in res.get_json()
