"""Módulo de conexión y configuración de SQLite con integridad referencial."""

import sqlite3
from pathlib import Path

RUTA_BD_POR_DEFECTO = Path("data") / "asistencia.sqlite"


def obtener_conexion(origen: str | Path = RUTA_BD_POR_DEFECTO) -> sqlite3.Connection:
    """Crea y retorna una conexión a SQLite con claves foráneas y WAL habilitados."""
    if isinstance(origen, Path):
        origen.parent.mkdir(parents=True, exist_ok=True)
        ruta_str = str(origen)
    else:
        ruta_str = origen

    conn = sqlite3.connect(ruta_str)
    conn.row_factory = sqlite3.Row

    # Integridad referencial estricta exigida por la Constitución (Principio 3)
    conn.execute("PRAGMA foreign_keys = ON;")

    # Modo WAL únicamente para bases de datos físicas en disco
    if ruta_str != ":memory:":
        conn.execute("PRAGMA journal_mode = WAL;")

    return conn
