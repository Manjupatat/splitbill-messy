import os

from fastapi.testclient import TestClient

from app.config import currency_label, database_path
from app.main import create_app
from app.routes_groups import _require_name


def create_client(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    return TestClient(create_app())


def test_creates_a_group(tmp_path, monkeypatch):
    client = create_client(tmp_path, monkeypatch)
    response = client.post(
        "/groups",
        json={"name": "Friday dinner", "participants": ["Dev", "Rhea", "Asha"]},
    )
    assert response.status_code == 201
    assert response.json()["name"] == "Friday dinner"


def test_group_preserves_apostrophe(tmp_path, monkeypatch):
    client = create_client(tmp_path, monkeypatch)
    response = client.post(
        "/groups",
        json={"name": "Dinner", "participants": ["O'Brien", "Asha"]},
    )

    assert response.status_code == 201
    assert response.json()["participants"] == ["O'Brien", "Asha"]


def test_rejects_blank_group_values(tmp_path, monkeypatch):
    client = create_client(tmp_path, monkeypatch)
    invalid_groups = [
        {"name": " ", "participants": ["Asha"]},
        {"name": "Dinner", "participants": []},
        {"name": "Dinner", "participants": [" "]},
        {"name": "Dinner", "participants": ["Asha", "Asha"]},
    ]

    for group in invalid_groups:
        assert client.post("/groups", json=group).status_code in (400, 422)


def test_reads_a_group(tmp_path, monkeypatch):
    client = create_client(tmp_path, monkeypatch)
    created = client.post(
        "/groups",
        json={"name": "Dinner", "participants": ["Asha", "Dev"]},
    )
    group_id = created.json()["id"]

    assert client.get(f"/groups/{group_id}").json() == created.json()
    assert client.get("/groups/999").status_code == 404


def test_group_validator_rejects_non_object():
    try:
        _require_name([])
    except ValueError as exc:
        assert str(exc) == "body"
    else:
        raise AssertionError("non-object payload should fail")


def test_config_defaults_and_overrides(monkeypatch):
    monkeypatch.delenv("SPLITBILL_DB", raising=False)
    monkeypatch.delenv("SPLITBILL_CURRENCY", raising=False)
    assert database_path() == "splitbill.db"
    assert currency_label() == "Rs"

    monkeypatch.setenv("SPLITBILL_DB", "custom.db")
    monkeypatch.setenv("SPLITBILL_CURRENCY", "INR")
    assert database_path() == "custom.db"
    assert currency_label() == "INR"
