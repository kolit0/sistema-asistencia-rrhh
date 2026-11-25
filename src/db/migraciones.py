"""Módulo de migraciones e inicialización de esquemas y semillas en SQLite."""

import sqlite3
from pathlib import Path

RUTA_SCHEMA = Path(__file__).parent / "schema.sql"

CONFIGURACION_INICIAL: dict[str, str] = {
    "hora_entrada": "08:00",
    "tolerancia_entrada_min": "10",
    "hora_salida_lunes_jueves": "17:00",
    "hora_salida_viernes": "17:00",
    "tolerancia_salida_min": "5",
    "descuento_almuerzo_min": "60",
    "umbral_almuerzo_horas": "5.0",
}

FERIADOS_OFICIALES_DEFECTO: list[tuple[str, str]] = [
    ("2026-01-01", "Año Nuevo"),
    ("2026-02-16", "Carnaval (Lunes)"),
    ("2026-02-17", "Carnaval (Martes)"),
    ("2026-04-02", "Jueves Santo"),
    ("2026-04-03", "Viernes Santo"),
    ("2026-04-19", "Proclamación de la Independencia"),
    ("2026-05-01", "Día Internacional del Trabajador"),
    ("2026-06-24", "Batalla de Carabobo"),
    ("2026-07-05", "Día de la Independencia"),
    ("2026-07-24", "Natalicio de Simón Bolívar"),
    ("2026-10-12", "Día de la Resistencia Indígena"),
    ("2026-12-24", "Víspera de Navidad"),
    ("2026-12-25", "Navidad"),
    ("2026-12-31", "Fin de Año"),
]


def inicializar_base_datos(conn: sqlite3.Connection) -> None:
    """Ejecuta el script DDL de creación de tablas y siembra los valores base iniciales."""
    with open(RUTA_SCHEMA, "r", encoding="utf-8") as f:
        ddl = f.read()

    with conn:
        conn.executescript(ddl)

        # Semilla de configuraciones por defecto
        for clave, valor in CONFIGURACION_INICIAL.items():
            conn.execute(
                "INSERT OR IGNORE INTO configuracion_jornada (clave, valor) VALUES (?, ?);",
                (clave, valor),
            )

        # Semilla de feriados oficiales por defecto
        for fecha, descripcion in FERIADOS_OFICIALES_DEFECTO:
            conn.execute(
                "INSERT OR IGNORE INTO feriados (fecha, descripcion) VALUES (?, ?);",
                (fecha, descripcion),
            )
