"""Conexión SQLite e inicialización de tablas."""

import os
import sqlite3
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "todos.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS todos (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT NOT NULL,
    description TEXT,
    status      TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'done')),
    created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
)
"""


def get_connection() -> sqlite3.Connection:
    """Abre una conexión a la base de datos indicada en TODOS_DB_PATH."""
    path = os.getenv("TODOS_DB_PATH", str(DEFAULT_DB_PATH))
    # FastAPI puede abrir la dependencia y ejecutar el endpoint en hilos distintos.
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Crea las tablas si no existen."""
    with closing(get_connection()) as conn, conn:
        conn.execute(SCHEMA)


def get_db() -> Iterator[sqlite3.Connection]:
    """Dependencia de FastAPI: una conexión por petición."""
    with closing(get_connection()) as conn:
        yield conn
