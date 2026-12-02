"""Servicio orquestador del cálculo de asistencia mensual y generación de DTOs para la interfaz (T10 / RF-3, RF-4, RF-6, RF-11)."""

import calendar
import sqlite3
from datetime import date

from src.core.detector_incidencias import (
    calcular_resumen_mensual,
    consolidar_jornada_diaria,
)
from src.core.models import JornadaDiaria
from src.db.repositorio_config import RepositorioConfiguracion
from src.db.repositorio_empleados import RepositorioEmpleados
from src.db.repositorio_justificaciones import RepositorioJustificaciones
from src.db.repositorio_marcajes import RepositorioMarcajes
from src.ui.modelos_tabla import FilaEmpleadoDTO, crear_celda_dto


def cargar_matriz_mensual(
    anio: int,
    mes: int,
    conexion: sqlite3.Connection,
    fecha_corte: date | None = None,
) -> tuple[int, list[FilaEmpleadoDTO]]:
    """Calcula y estructura toda la matriz mensual de asistencia y KPIs para la UI.

    Args:
        anio: Año seleccionado (e.g. 2026).
        mes: Mes seleccionado (1..12).
        conexion: Conexión SQLite activa.
        fecha_corte: Fecha máxima transcurrida para el cómputo de faltas (por defecto hoy).

    Returns:
        Tupla con (dias_del_mes, lista_de_filas_empleado_dto).
    """
    repo_empleados = RepositorioEmpleados(conexion)
    repo_marcajes = RepositorioMarcajes(conexion)
    repo_justificaciones = RepositorioJustificaciones(conexion)
    repo_config = RepositorioConfiguracion(conexion)

    params = repo_config.obtener_parametros()
    feriados = repo_config.listar_feriados()

    marcajes_por_emp_y_dia = repo_marcajes.obtener_por_mes_agrupados_por_empleado_y_dia(
        anio, mes
    )
    justificaciones_mes = repo_justificaciones.listar_por_mes(anio, mes)

    # Mostrar estrictamente los empleados activos en nómina.
    # Los empleados marcados como Inactivos permanecen ocultos incluso si AGL_001.TXT
    # contiene marcajes suyos (los datos crudos se preservan inmutables en SQLite).
    empleados = repo_empleados.listar_todos(solo_activos=True)
    if not empleados:
        dias_en_mes = calendar.monthrange(anio, mes)[1]
        return (dias_en_mes, [])

    dias_del_mes = calendar.monthrange(anio, mes)[1]
    filas: list[FilaEmpleadoDTO] = []

    for emp in empleados:
        emp_id = emp.id if emp.id is not None else 0
        marcajes_emp = marcajes_por_emp_y_dia.get(emp.en_no, {})
        dias_dict = {}
        jornadas_emp: list[JornadaDiaria] = []

        for dia in range(1, dias_del_mes + 1):
            fec = date(anio, mes, dia)
            marcajes_dia = marcajes_emp.get(fec, [])
            just_dia = justificaciones_mes.get((emp_id, fec))

            jornada = consolidar_jornada_diaria(
                empleado_id=emp_id,
                fecha=fec,
                marcajes_crudos=marcajes_dia,
                justificacion=just_dia,
                feriados=feriados,
                parametros=params,
                fecha_corte=fecha_corte,
            )
            jornadas_emp.append(jornada)
            celda_dto = crear_celda_dto(emp, jornada)
            dias_dict[dia] = celda_dto

        resumen_emp = calcular_resumen_mensual(
            emp_id, jornadas_emp, fecha_corte=fecha_corte
        )
        fila_dto = FilaEmpleadoDTO(
            empleado=emp,
            dias=dias_dict,
            resumen=resumen_emp,
        )
        filas.append(fila_dto)

    return (dias_del_mes, filas)
