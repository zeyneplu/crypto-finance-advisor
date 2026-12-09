"""Spending summary (step 4)."""
import pytest


def add(client, description, amount, date, category):
    res = client.post(
        "/api/expenses",
        json={"description": description, "amount": amount, "date": date, "category": category},
    )
    assert res.status_code == 201


@pytest.fixture
def filled(client):
    add(client, "Groceries", 20.10, "2026-10-05", "groceries")
    add(client, "Rent", 500, "2026-10-01", "housing")
    add(client, "Groceries", 30.20, "2026-11-05", "groceries")
    add(client, "Bus", 0.10, "2026-11-06", "transport")
    add(client, "Bus", 0.20, "2026-11-07", "transport")
    # A category cleared by the user counts as uncategorised.
    eid = client.get("/api/expenses").get_json()["expenses"][0]["id"]
    client.put(f"/api/expenses/{eid}", json={"category": None})
    return client


def test_empty_summary(client):
    assert client.get("/api/expenses/summary").get_json() == {
        "total": 0, "count": 0, "by_category": [], "by_month": [], "from": None, "to": None,
    }


def test_summary_totals_by_category_and_month(filled):
    body = filled.get("/api/expenses/summary").get_json()
    assert body["total"] == 550.6
    assert body["count"] == 5
    assert body["by_category"] == [
        {"category": "housing", "total": 500.0, "count": 1},
        {"category": "groceries", "total": 50.3, "count": 2},
        {"category": "uncategorised", "total": 0.2, "count": 1},
        {"category": "transport", "total": 0.1, "count": 1},
    ]
    assert body["by_month"] == [
        {"month": "2026-10", "total": 520.1, "count": 2},
        {"month": "2026-11", "total": 30.5, "count": 3},
    ]


def test_cent_sums_are_exact(filled):
    # 0.10 + 0.20 must not come out as 0.30000000000000004.
    nov = filled.get("/api/expenses/summary?from=2026-11-06").get_json()
    assert nov["total"] == 0.3


def test_summary_date_range_is_inclusive(filled):
    body = filled.get("/api/expenses/summary?from=2026-10-05&to=2026-11-05").get_json()
    assert (body["total"], body["count"]) == (50.3, 2)
    assert (body["from"], body["to"]) == ("2026-10-05", "2026-11-05")


@pytest.mark.parametrize("query", ["from=yesterday", "to=2026-02-30", "from=2026-12-01&to=2026-11-01"])
def test_bad_ranges_are_400(client, query):
    res = client.get(f"/api/expenses/summary?{query}")
    assert res.status_code == 400
    assert "error" in res.get_json()
