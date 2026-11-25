"""Fixtures globales para pruebas con pytest."""

import sqlite3
from collections.abc import Generator
from datetime import date, datetime

import pytest

from src.core.models import (
    CondicionEmpleado,
    Empleado,
    EstadoAuditoria,
    Justificacion,
    MarcajeCrudo,
)
from src.db.connection import obtener_conexion
from src.db.migraciones import inicializar_base_datos


@pytest.fixture
def db_memoria() -> Generator[sqlite3.Connection, None, None]:
    """Provee una conexión SQLite aislada en memoria con claves foráneas activas y esquema inicializado."""
    conn = obtener_conexion(":memory:")
    inicializar_base_datos(conn)
    yield conn
    conn.close()


@pytest.fixture
def empleado_muestra() -> Empleado:
    """Provee una entidad Empleado válida para pruebas."""
    return Empleado(
        id=1,
        en_no=101,
        cedula="V-12345678",
        nombre_completo="CARLOS PÉREZ",
        condicion=CondicionEmpleado.FIJO,
        activo=True,
    )


@pytest.fixture
def marcaje_muestra() -> MarcajeCrudo:
    """Provee un marcaje biométrico válido para pruebas."""
    return MarcajeCrudo(
        id=1,
        en_no=101,
        fecha_hora=datetime(2026, 10, 5, 8, 2, 15),
        modo=1,
    )


@pytest.fixture
def justificacion_muestra() -> Justificacion:
    """Provee un justificativo válido para pruebas."""
    return Justificacion(
        id=1,
        empleado_id=1,
        fecha=date(2026, 10, 5),
        estado=EstadoAuditoria.JUSTIFICADO,
        motivo="Permiso médico autorizado por IVSS",
    )
