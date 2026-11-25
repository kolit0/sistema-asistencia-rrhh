"""Pruebas de integración de la base de datos SQLite y restricciones de integridad (T1)."""

import sqlite3
from pathlib import Path

import pytest

from src.db.connection import obtener_conexion


def test_obtener_conexion_con_path(tmp_path: Path) -> None:
    """Verifica la creación de base de datos en disco mediante objeto Path."""
    ruta_bd = tmp_path / "subdir" / "test.sqlite"
    conn = obtener_conexion(ruta_bd)
    try:
        cursor = conn.execute("PRAGMA journal_mode;")
        assert cursor.fetchone()[0].upper() == "WAL"
    finally:
        conn.close()


def test_tablas_creadas_correctamente(db_memoria: sqlite3.Connection) -> None:
    """Verifica que todas las tablas del esquema relacional existan."""
    cursor = db_memoria.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
    tablas = {fila["name"] for fila in cursor.fetchall()}

    tablas_esperadas = {
        "empleados",
        "marcajes_crudos",
        "justificaciones",
        "feriados",
        "configuracion_jornada",
    }
    assert tablas_esperadas.issubset(tablas)


def test_semillas_iniciales_configuracion_y_feriados(
    db_memoria: sqlite3.Connection,
) -> None:
    """Verifica que las semillas de configuración y feriados se inserten en la inicialización."""
    cursor = db_memoria.cursor()

    # Parámetros de jornada
    cursor.execute(
        "SELECT valor FROM configuracion_jornada WHERE clave = 'hora_entrada';"
    )
    assert cursor.fetchone()["valor"] == "08:00"

    cursor.execute(
        "SELECT valor FROM configuracion_jornada WHERE clave = 'tolerancia_entrada_min';"
    )
    assert cursor.fetchone()["valor"] == "10"

    cursor.execute(
        "SELECT valor FROM configuracion_jornada WHERE clave = 'hora_salida_viernes';"
    )
    assert cursor.fetchone()["valor"] == "17:00"

    cursor.execute(
        "SELECT valor FROM configuracion_jornada WHERE clave = 'hora_salida_lunes_jueves';"
    )
    assert cursor.fetchone()["valor"] == "17:00"

    # Feriados precargados
    cursor.execute("SELECT COUNT(*) as total FROM feriados;")
    assert cursor.fetchone()["total"] >= 10


def test_integridad_referencial_marcajes_enno_inexistente(
    db_memoria: sqlite3.Connection,
) -> None:
    """Verifica que no se puedan insertar marcajes para un en_no no registrado en empleados."""
    with pytest.raises(sqlite3.IntegrityError):
        db_memoria.execute(
            "INSERT INTO marcajes_crudos (en_no, fecha_hora) VALUES (?, ?);",
            (9999, "2026-10-01 08:00:00"),
        )


def test_integridad_referencial_justificaciones_empleado_inexistente(
    db_memoria: sqlite3.Connection,
) -> None:
    """Verifica que no se puedan registrar justificaciones para un empleado inexistente."""
    with pytest.raises(sqlite3.IntegrityError):
        db_memoria.execute(
            "INSERT INTO justificaciones (empleado_id, fecha, estado, motivo) VALUES (?, ?, ?, ?);",
            (9999, "2026-10-01", "JUSTIFICADO", "Permiso"),
        )


def test_unicidad_y_idempotencia_marcajes_crudos(
    db_memoria: sqlite3.Connection,
) -> None:
    """Verifica que la clave (en_no, fecha_hora) impida duplicados exactos (RF-1)."""
    # 1. Crear empleado válido
    db_memoria.execute(
        "INSERT INTO empleados (en_no, nombre_completo) VALUES (?, ?);",
        (101, "CARLOS PÉREZ"),
    )

    # 2. Insertar primer marcaje
    db_memoria.execute(
        "INSERT INTO marcajes_crudos (en_no, fecha_hora) VALUES (?, ?);",
        (101, "2026-10-01 08:00:00"),
    )

    # 3. Insertar duplicado debe fallar con INSERT directo
    with pytest.raises(sqlite3.IntegrityError):
        db_memoria.execute(
            "INSERT INTO marcajes_crudos (en_no, fecha_hora) VALUES (?, ?);",
            (101, "2026-10-01 08:00:00"),
        )

    # 4. INSERT OR IGNORE debe ser idempotente y no duplicar filas
    db_memoria.execute(
        "INSERT OR IGNORE INTO marcajes_crudos (en_no, fecha_hora) VALUES (?, ?);",
        (101, "2026-10-01 08:00:00"),
    )

    cursor = db_memoria.execute(
        "SELECT COUNT(*) as total FROM marcajes_crudos WHERE en_no = 101;"
    )
    assert cursor.fetchone()["total"] == 1


def test_unicidad_justificacion_por_empleado_y_fecha(
    db_memoria: sqlite3.Connection,
) -> None:
    """Verifica que no se dupliquen justificaciones en la misma fecha para el mismo empleado (RF-6)."""
    cursor = db_memoria.execute(
        "INSERT INTO empleados (en_no, nombre_completo) VALUES (?, ?);",
        (202, "ANA GÓMEZ"),
    )
    emp_id = cursor.lastrowid

    db_memoria.execute(
        "INSERT INTO justificaciones (empleado_id, fecha, estado, motivo) VALUES (?, ?, ?, ?);",
        (emp_id, "2026-10-10", "JUSTIFICADO", "Permiso médico"),
    )

    with pytest.raises(sqlite3.IntegrityError):
        db_memoria.execute(
            "INSERT INTO justificaciones (empleado_id, fecha, estado, motivo) VALUES (?, ?, ?, ?);",
            (emp_id, "2026-10-10", "INJUSTIFICADO", "Otro motivo"),
        )


def test_on_delete_cascade_justificaciones(db_memoria: sqlite3.Connection) -> None:
    """Verifica que eliminar un empleado limpie sus justificaciones automáticamente."""
    cursor = db_memoria.execute(
        "INSERT INTO empleados (en_no, nombre_completo) VALUES (?, ?);",
        (303, "LUIS RIVAS"),
    )
    emp_id = cursor.lastrowid

    db_memoria.execute(
        "INSERT INTO justificaciones (empleado_id, fecha, estado, motivo) VALUES (?, ?, ?, ?);",
        (emp_id, "2026-10-05", "JUSTIFICADO", "Cita médica"),
    )

    # Eliminar empleado
    db_memoria.execute("DELETE FROM empleados WHERE id = ?;", (emp_id,))

    cursor = db_memoria.execute(
        "SELECT COUNT(*) as total FROM justificaciones WHERE empleado_id = ?;",
        (emp_id,),
    )
    assert cursor.fetchone()["total"] == 0


def test_on_delete_restrict_marcajes_inmutables(db_memoria: sqlite3.Connection) -> None:
    """Verifica que no se pueda eliminar un empleado si tiene marcajes crudos vinculados (Inmutabilidad)."""
    db_memoria.execute(
        "INSERT INTO empleados (en_no, nombre_completo) VALUES (?, ?);",
        (404, "PEDRO NAVARRO"),
    )
    db_memoria.execute(
        "INSERT INTO marcajes_crudos (en_no, fecha_hora) VALUES (?, ?);",
        (404, "2026-10-01 08:00:00"),
    )

    # Intento de borrar el empleado debe fallar por RESTRICT
    with pytest.raises(sqlite3.IntegrityError):
        db_memoria.execute("DELETE FROM empleados WHERE en_no = 404;")


def test_check_constraints_esquema(db_memoria: sqlite3.Connection) -> None:
    """Verifica que los CHECK constraints de SQLite rechacen valores fuera de catálogo."""
    # Condición inválida en empleados
    with pytest.raises(sqlite3.IntegrityError):
        db_memoria.execute(
            "INSERT INTO empleados (en_no, nombre_completo, condicion) VALUES (?, ?, ?);",
            (505, "ELENA VEGA", "INVALIDO"),
        )

    # Estado inválido en justificaciones
    cursor = db_memoria.execute(
        "INSERT INTO empleados (en_no, nombre_completo) VALUES (?, ?);",
        (606, "MIGUEL TORRES"),
    )
    emp_id = cursor.lastrowid

    with pytest.raises(sqlite3.IntegrityError):
        db_memoria.execute(
            "INSERT INTO justificaciones (empleado_id, fecha, estado, motivo) VALUES (?, ?, ?, ?);",
            (emp_id, "2026-10-01", "ESTADO_DESCONOCIDO", "Motivo"),
        )
