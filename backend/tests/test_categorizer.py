"""Automatic expense categorisation (step 3).

The held-out descriptions below are hand-written for these tests and must not
appear in the training seed, so the accuracy check measures generalisation,
not memorisation.
"""
import csv
import sqlite3

import pytest

from app import create_app
from app.categorizer import SEED_PATH

HELD_OUT = [
    ("Pizza delivery Friday night", "food"),
    ("Sushi lunch with coworkers", "food"),
    ("Iced latte at the cafe", "food"),
    ("Weekly supermarket shop", "groceries"),
    ("Fruit and vegetables at the market", "groceries"),
    ("Monthly metro pass", "transport"),
    ("Uber ride to the airport", "transport"),
    ("Petrol station fill up", "transport"),
    ("Rent for December", "housing"),
    ("Electricity bill", "utilities"),
    ("Mobile phone plan bill", "utilities"),
    ("Cinema tickets for two", "entertainment"),
    ("Concert ticket", "entertainment"),
    ("Running shoes from the sports store", "shopping"),
    ("New jacket from H&M", "shopping"),
    ("Pharmacy painkillers", "health"),
    ("Dentist appointment", "health"),
    ("Spotify premium monthly", "subscriptions"),
    ("Netflix subscription renewal", "subscriptions"),
    ("Textbook for algorithms course", "education"),
    ("Udemy Python course", "education"),
]


def seed_descriptions():
    with open(SEED_PATH, newline="") as f:
        return {row["description"].strip().lower() for row in csv.DictReader(f)}


def test_held_out_examples_are_not_in_the_training_seed():
    leaked = [d for d, _ in HELD_OUT if d.lower() in seed_descriptions()]
    assert leaked == []


def test_classifier_generalises_to_held_out_descriptions(client):
    correct = []
    for description, expected in HELD_OUT:
        got = client.post("/api/expenses/classify", json={"description": description}).get_json()
        correct.append(got["category"] == expected)
    # 17 of 21 = 80 %. A floor, not a claim about real-world accuracy.
    assert sum(correct) >= 17, [d for (d, _), ok in zip(HELD_OUT, correct) if not ok]


def test_classify_returns_category_and_confidence(client):
    res = client.post("/api/expenses/classify", json={"description": "Netflix subscription renewal"})
    assert res.status_code == 200
    body = res.get_json()
    assert body["category"] == "subscriptions"
    assert 0 < body["confidence"] <= 1


def test_unrecognisable_text_falls_back_to_other(client):
    body = client.post("/api/expenses/classify", json={"description": "qzxv wpt"}).get_json()
    assert body["category"] == "other"


@pytest.mark.parametrize("payload", [{}, {"description": ""}, {"description": 3}, {"description": "x" * 201}])
def test_classify_rejects_invalid_description(client, payload):
    res = client.post("/api/expenses/classify", json=payload)
    assert res.status_code == 400
    assert "description" in res.get_json()["errors"]


def test_create_without_category_is_categorised_automatically(client):
    body = client.post("/api/expenses", json={"description": "Uber ride home", "amount": 12}).get_json()
    assert body["category"] == "transport"
    assert body["category_source"] == "auto"


def test_create_with_category_keeps_the_users_choice(client):
    body = client.post(
        "/api/expenses", json={"description": "Uber ride home", "amount": 12, "category": "work"}
    ).get_json()
    assert body["category"] == "work"
    assert body["category_source"] == "user"


def test_explicit_null_category_is_categorised_automatically(client):
    body = client.post(
        "/api/expenses", json={"description": "Electricity bill", "amount": 40, "category": None}
    ).get_json()
    assert body["category"] == "utilities"
    assert body["category_source"] == "auto"


def test_changing_the_category_marks_it_as_the_users(client):
    eid = client.post("/api/expenses", json={"description": "Uber ride home", "amount": 12}).get_json()["id"]
    body = client.put(f"/api/expenses/{eid}", json={"category": "work"}).get_json()
    assert body["category"] == "work"
    assert body["category_source"] == "user"


def test_clearing_the_category_leaves_it_empty(client):
    eid = client.post("/api/expenses", json={"description": "Uber ride home", "amount": 12}).get_json()["id"]
    body = client.put(f"/api/expenses/{eid}", json={"category": None}).get_json()
    assert body["category"] is None
    assert body["category_source"] is None


def test_database_from_step_2_is_upgraded_in_place(tmp_path):
    path = tmp_path / "old.db"
    conn = sqlite3.connect(path)
    conn.executescript(
        """
        CREATE TABLE expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT, description TEXT NOT NULL,
            amount_cents INTEGER NOT NULL CHECK (amount_cents > 0), category TEXT,
            date TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
        );
        INSERT INTO expenses (description, amount_cents, category, date)
        VALUES ('Old row', 500, 'food', '2026-01-01');
        """
    )
    conn.commit()
    conn.close()

    client = create_app({"TESTING": True, "DATABASE_PATH": str(path)}).test_client()
    rows = client.get("/api/expenses").get_json()["expenses"]
    assert [(r["description"], r["category"], r["category_source"]) for r in rows] == [
        ("Old row", "food", "user")
    ]
    created = client.post("/api/expenses", json={"description": "Electricity bill", "amount": 40}).get_json()
    assert created["category_source"] == "auto"


def test_no_model_file_is_written(tmp_path):
    create_app({"TESTING": True, "DATABASE_PATH": str(tmp_path / "a.db")})
    from pathlib import Path

    backend = Path(__file__).resolve().parent.parent
    assert list(backend.rglob("*.pkl")) + list(backend.rglob("*.joblib")) == []
