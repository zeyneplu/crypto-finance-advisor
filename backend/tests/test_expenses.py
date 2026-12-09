import pytest

VALID = {"description": "Coffee at Starbucks", "amount": 4.5, "category": "food", "date": "2026-11-30"}


def create(client, **overrides):
    return client.post("/api/expenses", json={**VALID, **overrides})


def test_list_is_empty_at_start(client):
    res = client.get("/api/expenses")
    assert res.status_code == 200
    assert res.get_json() == {"expenses": []}


def test_create_returns_the_stored_expense(client):
    res = create(client)
    assert res.status_code == 201
    body = res.get_json()
    assert body["id"] > 0
    assert body["description"] == "Coffee at Starbucks"
    assert body["amount"] == 4.5
    assert body["category"] == "food"
    assert body["date"] == "2026-11-30"
    assert body["created_at"]


def test_create_defaults_date_to_today(client):
    from datetime import date

    res = client.post("/api/expenses", json={"description": "Bus", "amount": 2})
    assert res.status_code == 201
    assert res.get_json()["date"] == date.today().isoformat()
    # A missing category is filled in automatically: see test_categorizer.py.


def test_create_trims_text_and_lowercases_category(client):
    body = create(client, description="  Taxi  ", category=" Transport ").get_json()
    assert body["description"] == "Taxi"
    assert body["category"] == "transport"


def test_amount_is_stored_exactly_to_the_cent(client):
    # 0.1 + 0.2 style float error must not leak through storage.
    eid = create(client, amount=19.99).get_json()["id"]
    assert client.get(f"/api/expenses/{eid}").get_json()["amount"] == 19.99


def test_list_is_newest_date_first(client):
    create(client, description="old", date="2026-01-01")
    create(client, description="new", date="2026-06-01")
    create(client, description="mid", date="2026-03-01")
    names = [e["description"] for e in client.get("/api/expenses").get_json()["expenses"]]
    assert names == ["new", "mid", "old"]


def test_get_one_and_missing(client):
    eid = create(client).get_json()["id"]
    assert client.get(f"/api/expenses/{eid}").get_json()["id"] == eid
    res = client.get("/api/expenses/9999")
    assert res.status_code == 404
    assert res.get_json() == {"error": "expense not found"}


def test_update_changes_only_given_fields(client):
    eid = create(client).get_json()["id"]
    res = client.put(f"/api/expenses/{eid}", json={"amount": 5.25, "category": None})
    assert res.status_code == 200
    body = res.get_json()
    assert body["amount"] == 5.25
    assert body["category"] is None
    assert body["description"] == "Coffee at Starbucks"
    assert body["date"] == "2026-11-30"


def test_update_missing_is_404(client):
    assert client.put("/api/expenses/9999", json={"amount": 1}).status_code == 404


def test_update_with_no_fields_is_400(client):
    eid = create(client).get_json()["id"]
    assert client.put(f"/api/expenses/{eid}", json={}).status_code == 400


def test_delete_removes_the_expense(client):
    eid = create(client).get_json()["id"]
    assert client.delete(f"/api/expenses/{eid}").status_code == 204
    assert client.get(f"/api/expenses/{eid}").status_code == 404
    assert client.delete(f"/api/expenses/{eid}").status_code == 404


@pytest.mark.parametrize(
    "overrides, field",
    [
        ({"description": ""}, "description"),
        ({"description": "   "}, "description"),
        ({"description": 5}, "description"),
        ({"description": "x" * 201}, "description"),
        ({"amount": 0}, "amount"),
        ({"amount": -3}, "amount"),
        ({"amount": "4.50"}, "amount"),
        ({"amount": True}, "amount"),
        ({"amount": 1.005}, "amount"),
        ({"amount": 1e12}, "amount"),
        ({"category": 7}, "category"),
        ({"category": "c" * 51}, "category"),
        ({"date": "30/11/2026"}, "date"),
        ({"date": "2026-02-30"}, "date"),
        ({"date": 20261130}, "date"),
    ],
)
def test_create_rejects_invalid_input(client, overrides, field):
    res = create(client, **overrides)
    assert res.status_code == 400
    assert field in res.get_json()["errors"]
    assert client.get("/api/expenses").get_json() == {"expenses": []}


def test_create_reports_missing_required_fields(client):
    res = client.post("/api/expenses", json={})
    assert res.status_code == 400
    assert set(res.get_json()["errors"]) == {"description", "amount"}


def test_create_rejects_unknown_fields(client):
    res = create(client, id=99)
    assert res.status_code == 400
    assert "id" in res.get_json()["errors"]


@pytest.mark.parametrize("payload", ["not json", "[1, 2]", '"text"'])
def test_non_object_body_is_400(client, payload):
    res = client.post("/api/expenses", data=payload, content_type="application/json")
    assert res.status_code == 400
    assert "error" in res.get_json()


def test_update_rejects_invalid_input_and_leaves_row_unchanged(client):
    eid = create(client).get_json()["id"]
    res = client.put(f"/api/expenses/{eid}", json={"amount": -1})
    assert res.status_code == 400
    assert client.get(f"/api/expenses/{eid}").get_json()["amount"] == 4.5


def test_data_persists_across_app_instances(tmp_path):
    from app import create_app

    cfg = {"TESTING": True, "DATABASE_PATH": str(tmp_path / "nested" / "p.db")}
    create_app(cfg).test_client().post("/api/expenses", json=VALID)
    listed = create_app(cfg).test_client().get("/api/expenses").get_json()["expenses"]
    assert len(listed) == 1
