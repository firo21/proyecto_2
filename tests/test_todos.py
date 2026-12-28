"""Tests de la API. Cada test usa su propia base de datos temporal."""

import pytest
from fastapi.testclient import TestClient

from src.main import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("TODOS_DB_PATH", str(tmp_path / "test.db"))
    with TestClient(app) as test_client:
        yield test_client


def create(client, title="Comprar pan", description=None):
    response = client.post("/api/todos", json={"title": title, "description": description})
    assert response.status_code == 201
    return response.json()


def test_create_todo(client):
    todo = create(client, "  Comprar pan  ", "Integral")

    assert todo["id"] == 1
    assert todo["title"] == "Comprar pan"
    assert todo["description"] == "Integral"
    assert todo["status"] == "pending"


@pytest.mark.parametrize(
    "body",
    [{}, {"title": ""}, {"title": "   "}, {"title": 123}, {"title": "a", "extra": 1}],
)
def test_create_todo_invalid(client, body):
    assert client.post("/api/todos", json=body).status_code == 422


def test_list_todos_and_filter_by_status(client):
    first = create(client, "Uno")
    second = create(client, "Dos")
    client.patch(f"/api/todos/{second['id']}", json={"status": "done"})

    def ids(url):
        return [todo["id"] for todo in client.get(url).json()]

    assert ids("/api/todos") == [first["id"], second["id"]]
    assert ids("/api/todos?status=pending") == [first["id"]]
    assert ids("/api/todos?status=done") == [second["id"]]
    assert client.get("/api/todos?status=otro").status_code == 422


def test_get_todo(client):
    todo = create(client)

    response = client.get(f"/api/todos/{todo['id']}")

    assert response.status_code == 200
    assert response.json() == todo


def test_update_todo(client):
    todo = create(client, description="Integral")

    response = client.patch(
        f"/api/todos/{todo['id']}", json={"title": "Comprar leche", "status": "done"}
    )

    assert response.status_code == 200
    assert response.json() == {**todo, "title": "Comprar leche", "status": "done"}


def test_update_todo_clears_description(client):
    todo = create(client, description="Integral")

    response = client.patch(f"/api/todos/{todo['id']}", json={"description": None})

    assert response.json()["description"] is None


@pytest.mark.parametrize(
    "body",
    [{}, {"title": None}, {"status": None}, {"status": "otro"}, {"title": " "}, {"id": 9}],
)
def test_update_todo_invalid(client, body):
    todo = create(client)

    assert client.patch(f"/api/todos/{todo['id']}", json=body).status_code == 422
    assert client.get(f"/api/todos/{todo['id']}").json() == todo


def test_delete_todo(client):
    todo = create(client)

    response = client.delete(f"/api/todos/{todo['id']}")

    assert response.status_code == 204
    assert response.content == b""
    assert client.get(f"/api/todos/{todo['id']}").status_code == 404


@pytest.mark.parametrize("method", ["GET", "PATCH", "DELETE"])
def test_todo_not_found(client, method):
    body = {"title": "x"} if method == "PATCH" else None

    response = client.request(method, "/api/todos/999", json=body)

    assert response.status_code == 404
    assert response.json() == {"detail": "Tarea 999 no encontrada"}


def test_id_out_of_range(client):
    assert client.get(f"/api/todos/{2**63}").status_code == 422
