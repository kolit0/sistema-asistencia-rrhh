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


def test_empleado_inactivo_permanece_oculto_aun_con_marcajes_agl(
    db_memoria: sqlite3.Connection,
) -> None:
    """Verifica que un empleado marcado como Inactivo no vuelva a aparecer en la matriz tras importar AGL."""
    repo_emp = RepositorioEmpleados(db_memoria)
    emp_activo = repo_emp.obtener_o_crear(en_no=101, nombre_por_defecto="PEDRO PÉREZ")
    emp_inactivo = repo_emp.obtener_o_crear(en_no=102, nombre_por_defecto="LUIS RETIRO")

    # Marcar empleado 102 como Inactivo
    repo_emp.actualizar(
        empleado_id=emp_inactivo.id,  # type: ignore[arg-type]
        nombre_completo=emp_inactivo.nombre_completo,
        cedula=emp_inactivo.cedula,
        condicion=emp_inactivo.condicion,
        activo=False,
    )

    # Insertar marcajes para ambos en Octubre 2026 (simulando importación de AGL_001.TXT)
    repo_mar = RepositorioMarcajes(db_memoria)
    repo_mar.insertar_masivo(
        [
            (101, "2026-10-01 08:00:00", 1),
            (101, "2026-10-01 17:00:00", 1),
            (102, "2026-10-01 08:00:00", 1),
            (102, "2026-10-01 17:00:00", 1),
        ]
    )

    _, filas = cargar_matriz_mensual(anio=2026, mes=10, conexion=db_memoria)
    assert len(filas) == 1
    assert filas[0].empleado.id == emp_activo.id

    # Si RRHH lo reactiva después, sus marcajes crudos siguen intactos
    repo_emp.actualizar(
        empleado_id=emp_inactivo.id,  # type: ignore[arg-type]
        nombre_completo=emp_inactivo.nombre_completo,
        cedula=emp_inactivo.cedula,
        condicion=emp_inactivo.condicion,
        activo=True,
    )
    _, filas_post = cargar_matriz_mensual(anio=2026, mes=10, conexion=db_memoria)
    assert len(filas_post) == 2
