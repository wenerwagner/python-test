"""Happy-path smoke tests for the charges service.

These tests currently pass. That doesn't mean the service is correct.
"""
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


def test_create_charge_returns_201_for_a_fresh_key():
    resp = client.post("/charges", json={
        "idempotencyKey": "test_fresh_key",
        "amount": 12.50,
        "currency": "USD",
        "customerEmail": "happy@example.com",
        "cardToken": "tok_visa",
    })
    assert resp.status_code == 201
    body = resp.json()
    assert body["amount"] == 12.50
    assert body["currency"] == "USD"
    assert body["status"] == "succeeded"
    assert body["id"].startswith("ch_")


def test_get_charge_by_id_after_create():
    create = client.post("/charges", json={
        "idempotencyKey": "test_get_key",
        "amount": 9.99,
        "currency": "USD",
        "customerEmail": "happy@example.com",
        "cardToken": "tok_visa",
    })
    assert create.status_code == 201
    charge_id = create.json()["id"]

    fetched = client.get(f"/charges/{charge_id}")
    assert fetched.status_code == 200
    assert fetched.json()["id"] == charge_id


def test_missing_idempotency_key_returns_400():
    resp = client.post("/charges", json={
        "idempotencyKey": "",
        "amount": 1.00,
        "currency": "USD",
        "customerEmail": "x@y.com",
        "cardToken": "tok_visa",
    })
    assert resp.status_code == 400
