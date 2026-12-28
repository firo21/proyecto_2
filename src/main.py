"""Aplicación FastAPI y endpoints de la lista de tareas."""

import logging
import sqlite3
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Path, Request, Response, status
from fastapi.responses import JSONResponse

from src.database import get_db, init_db
from src.models import Status, Todo, TodoCreate, TodoUpdate

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    init_db()
    yield


app = FastAPI(title="API de tareas", lifespan=lifespan)

DB = Annotated[sqlite3.Connection, Depends(get_db)]
# El máximo es el mayor INTEGER de SQLite; por encima, sqlite3 lanza OverflowError.
TodoId = Annotated[int, Path(ge=1, le=2**63 - 1)]


@app.exception_handler(sqlite3.Error)
async def database_error_handler(_: Request, exc: sqlite3.Error) -> JSONResponse:
    logger.error("Error de base de datos", exc_info=exc)
    return JSONResponse(status_code=500, content={"detail": "Error de base de datos"})


def fetch_todo(db: sqlite3.Connection, todo_id: int) -> Todo:
    """Devuelve la tarea o lanza un 404. Único punto para el error de 'no encontrada'."""
    row = db.execute("SELECT * FROM todos WHERE id = ?", (todo_id,)).fetchone()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Tarea {todo_id} no encontrada")
    return Todo(**row)


@app.get("/api/todos")
def list_todos(db: DB, status: Status | None = None) -> list[Todo]:
    query = "SELECT * FROM todos"
    params: tuple[str, ...] = ()
    if status is not None:
        query += " WHERE status = ?"
        params = (status,)
    rows = db.execute(f"{query} ORDER BY id", params).fetchall()
    return [Todo(**row) for row in rows]


@app.get("/api/todos/{todo_id}")
def get_todo(todo_id: TodoId, db: DB) -> Todo:
    return fetch_todo(db, todo_id)


@app.post("/api/todos", status_code=status.HTTP_201_CREATED)
def create_todo(payload: TodoCreate, db: DB) -> Todo:
    with db:
        cursor = db.execute(
            "INSERT INTO todos (title, description) VALUES (?, ?)",
            (payload.title, payload.description),
        )
    return fetch_todo(db, cursor.lastrowid)


@app.patch("/api/todos/{todo_id}")
def update_todo(todo_id: TodoId, payload: TodoUpdate, db: DB) -> Todo:
    changes = payload.model_dump(exclude_unset=True)
    # Los nombres de columna salen de los campos del modelo, no del cliente.
    assignments = ", ".join(f"{column} = ?" for column in changes)
    with db:
        db.execute(f"UPDATE todos SET {assignments} WHERE id = ?", (*changes.values(), todo_id))
    return fetch_todo(db, todo_id)


@app.delete("/api/todos/{todo_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_todo(todo_id: TodoId, db: DB) -> Response:
    fetch_todo(db, todo_id)
    with db:
        db.execute("DELETE FROM todos WHERE id = ?", (todo_id,))
    return Response(status_code=status.HTTP_204_NO_CONTENT)
