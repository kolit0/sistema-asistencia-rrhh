"""Pruebas de integración para el servicio orquestador de asistencia mensual (T10)."""

import sqlite3

from src.db.repositorio_empleados import RepositorioEmpleados
from src.db.repositorio_marcajes import RepositorioMarcajes
from src.services.servicio_asistencia import cargar_matriz_mensual


def test_cargar_matriz_mensual_orquestacion(
    db_memoria: sqlite3.Connection,
) -> None:
    """Verifica que el orquestador genere la matriz y filas completas para la interfaz."""
    repo_emp = RepositorioEmpleados(db_memoria)
    emp = repo_emp.obtener_o_crear(en_no=101, nombre_por_defecto="PEDRO PÉREZ")

    repo_mar = RepositorioMarcajes(db_memoria)
    marcajes = [
        (101, "2026-10-01 08:00:00", 1),
        (101, "2026-10-01 17:00:00", 1),
    ]
    repo_mar.insertar_masivo(marcajes)

    dias_del_mes, filas = cargar_matriz_mensual(anio=2026, mes=10, conexion=db_memoria)
    assert dias_del_mes == 31
    assert len(filas) == 1
    assert filas[0].empleado.id == emp.id
    assert filas[0].resumen.dias_asistidos == 1

    celda_dia_1 = filas[0].dias[1]
    assert celda_dia_1.texto_mostrado == "08:00"
    assert celda_dia_1.es_incidencia is False
