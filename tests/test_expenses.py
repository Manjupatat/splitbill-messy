import os

from fastapi.testclient import TestClient

from app.main import create_app
from app.models import transfer_payload
from app.notifications import format_summary
from app.routes_expenses import _check_expense, _require_description, _require_payer


def create_client(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    return TestClient(create_app())


def test_stores_an_expense(tmp_path, monkeypatch):
    client = create_client(tmp_path, monkeypatch)
    created = client.post("/groups", json={"name": "Trip", "participants": ["Asha", "Dev"]})
    group_id = created.json()["id"]
    response = client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Asha", "amount": "50.00", "description": "cab"},
    )
    assert response.status_code == 201
    assert response.json()["payer"] == "Asha"


def test_settlement_distributes_remainder_to_earlier_names(tmp_path, monkeypatch):
    client = create_client(tmp_path, monkeypatch)
    created = client.post(
        "/groups",
        json={"name": "Dinner", "participants": ["Dev", "Rhea", "Asha"]},
    )
    group_id = created.json()["id"]
    response = client.post(
        f"/groups/{group_id}/expenses",
        json={
            "payer": "Asha",
            "amount": "100.00",
            "description": "dinner",
            "participants": ["Dev", "Rhea", "Asha"],
        },
    )

    assert response.status_code == 201
    assert client.get(f"/groups/{group_id}/settlement").json() == {
        "transfers": [
            {"from": "Dev", "to": "Asha", "amount": "34.00"},
            {"from": "Rhea", "to": "Asha", "amount": "33.00"},
        ]
    }


def test_omitted_participants_uses_group_order(tmp_path, monkeypatch):
    client = create_client(tmp_path, monkeypatch)
    created = client.post(
        "/groups",
        json={"name": "Dinner", "participants": ["Dev", "Rhea", "Asha"]},
    )
    group_id = created.json()["id"]
    response = client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Asha", "amount": "100.00", "description": "dinner"},
    )

    assert response.status_code == 201
    assert response.json()["participants"] == ["Dev", "Rhea", "Asha"]


def test_self_only_expense_creates_no_transfer(tmp_path, monkeypatch):
    client = create_client(tmp_path, monkeypatch)
    created = client.post(
        "/groups",
        json={"name": "Dinner", "participants": ["Asha", "Dev"]},
    )
    group_id = created.json()["id"]
    client.post(
        f"/groups/{group_id}/expenses",
        json={
            "payer": "Asha",
            "amount": "25.00",
            "description": "snack",
            "participants": ["Asha"],
        },
    )

    assert client.get(f"/groups/{group_id}/settlement").json() == {"transfers": []}


def test_rejects_bad_expense_inputs(tmp_path, monkeypatch):
    client = create_client(tmp_path, monkeypatch)
    created = client.post(
        "/groups",
        json={"name": "Dinner", "participants": ["Asha", "Dev"]},
    )
    group_id = created.json()["id"]
    invalid_expenses = [
        {"amount": "10.00", "description": "missing payer"},
        {"payer": "Asha", "amount": "10", "description": "bad amount"},
        {"payer": "Asha", "amount": "0.00", "description": "zero"},
        {"payer": "Nobody", "amount": "10.00", "description": "unknown payer"},
        {"payer": "Asha", "amount": "10.00"},
        {"payer": "Asha", "amount": "10.00", "description": "empty", "participants": []},
        {
            "payer": "Asha",
            "amount": "10.00",
            "description": "duplicate",
            "participants": ["Asha", "Asha"],
        },
        {
            "payer": "Asha",
            "amount": "10.00",
            "description": "unknown participant",
            "participants": ["Nobody"],
        },
    ]

    for expense in invalid_expenses:
        assert client.post(f"/groups/{group_id}/expenses", json=expense).status_code in (400, 422)


def test_missing_group_is_not_found(tmp_path, monkeypatch):
    client = create_client(tmp_path, monkeypatch)

    assert client.post("/groups/999/expenses", json={}).status_code == 404
    assert client.get("/groups/999/settlement").status_code == 404
    assert client.get("/groups/999/summary").status_code == 404


def test_summary_uses_configured_currency(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_CURRENCY", "INR")
    client = create_client(tmp_path, monkeypatch)
    created = client.post(
        "/groups",
        json={"name": "Dinner", "participants": ["Asha", "Dev"]},
    )
    group_id = created.json()["id"]
    client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Asha", "amount": "10.00", "description": "snack"},
    )

    assert client.get(f"/groups/{group_id}/summary").json() == {
        "summary": "Dinner | Dev pays Asha INR 5.00"
    }
    assert format_summary("Dinner", []) == "Dinner is settled"


def test_expense_validator_rejects_non_object_and_invalid_member():
    try:
        _check_expense([], ["Asha"])
    except ValueError as exc:
        assert str(exc) == "body"
    else:
        raise AssertionError("non-object payload should fail")

    try:
        _check_expense(
            {
                "payer": "Asha",
                "amount": "10.00",
                "description": "snack",
                "participants": [" "],
            },
            ["Asha"],
        )
    except ValueError as exc:
        assert str(exc) == "participant"
    else:
        raise AssertionError("blank participant should fail")


def test_expense_validation_helpers():
    assert _require_payer({"payer": " Asha "}, ["Asha"]) == "Asha"
    assert _require_description({"description": " snack "}) == "snack"

    try:
        _require_payer({"payer": "Nobody"}, ["Asha"])
    except ValueError as exc:
        assert str(exc) == "payer"
    else:
        raise AssertionError("unknown payer should fail")


def test_transfer_payload():
    assert transfer_payload("Dev", "Asha", "34.00") == {
        "from": "Dev",
        "to": "Asha",
        "amount": "34.00",
    }
