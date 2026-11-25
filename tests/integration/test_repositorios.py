"""Pruebas de integración para los repositorios de datos (T8)."""

import sqlite3
from datetime import date, time
from decimal import Decimal

from src.core.models import CondicionEmpleado, EstadoAuditoria, ParametrosJornada
from src.db.repositorio_config import RepositorioConfiguracion
from src.db.repositorio_empleados import RepositorioEmpleados
from src.db.repositorio_justificaciones import RepositorioJustificaciones
from src.db.repositorio_marcajes import RepositorioMarcajes


def test_repositorio_empleados_crud(db_memoria: sqlite3.Connection) -> None:
    """Verifica la persistencia y actualización de empleados."""
    repo = RepositorioEmpleados(db_memoria)

    # 1. Crear automáticamente
    emp1 = repo.obtener_o_crear(en_no=105, nombre_por_defecto="PEDRO INFANTE")
    assert emp1.en_no == 105
    assert emp1.nombre_completo == "PEDRO INFANTE"
    assert emp1.activo is True

    # 2. Re-obtener
    emp_recup = repo.obtener_por_enno(105)
    assert emp_recup is not None
    assert emp_recup.id == emp1.id

    # 3. Actualizar datos
    repo.actualizar(
        empleado_id=emp1.id,  # type: ignore[arg-type]
        nombre_completo="PEDRO A. INFANTE",
        cedula="V-99887766",
        condicion=CondicionEmpleado.EVENTUAL,
        activo=False,
    )

    emp_act = repo.obtener_por_enno(105)
    assert emp_act is not None
    assert emp_act.nombre_completo == "PEDRO A. INFANTE"
    assert emp_act.cedula == "V-99887766"
    assert emp_act.condicion == CondicionEmpleado.EVENTUAL
    assert emp_act.activo is False

    # 4. Listar
    todos = repo.listar_todos()
    assert len(todos) >= 1


def test_repositorio_marcajes_inmutabilidad(
    db_memoria: sqlite3.Connection,
) -> None:
    """Verifica la inserción masiva idempotente y recuperación de marcajes."""
    repo_emp = RepositorioEmpleados(db_memoria)
    repo_emp.obtener_o_crear(en_no=101, nombre_por_defecto="ANA LÓPEZ")

    repo_mar = RepositorioMarcajes(db_memoria)
    marcajes = [
        (101, "2026-10-05 08:00:00", 1),
        (101, "2026-10-05 17:00:00", 1),
        (101, "2026-10-05 08:00:00", 1),  # Duplicado
    ]

    insertados = repo_mar.insertar_masivo(marcajes)
    assert insertados == 2  # Ignoró el duplicado

    agrupados = repo_mar.obtener_por_mes_agrupados_por_empleado_y_dia(2026, 10)
    assert 101 in agrupados
    assert date(2026, 10, 5) in agrupados[101]
    assert len(agrupados[101][date(2026, 10, 5)]) == 2


def test_repositorio_justificaciones_crud(
    db_memoria: sqlite3.Connection,
) -> None:
    """Verifica el guardado, recuperación y eliminación de justificaciones."""
    repo_emp = RepositorioEmpleados(db_memoria)
    emp = repo_emp.obtener_o_crear(en_no=102, nombre_por_defecto="LUIS DÍAZ")

    repo_just = RepositorioJustificaciones(db_memoria)
    fec = date(2026, 10, 6)

    # 1. Guardar justificación válida
    just = repo_just.guardar_o_actualizar(
        empleado_id=emp.id,  # type: ignore[arg-type]
        fecha=fec,
        estado=EstadoAuditoria.JUSTIFICADO,
        motivo="Permiso de duelo familiar",
    )
    assert just is not None
    assert just.estado == EstadoAuditoria.JUSTIFICADO
    assert just.motivo == "Permiso de duelo familiar"

    # 2. Consultar por mes
    por_mes = repo_just.listar_por_mes(2026, 10)
    assert (emp.id, fec) in por_mes

    # 3. Eliminar (reversión a pendiente)
    borrado = repo_just.eliminar(emp.id, fec)  # type: ignore[arg-type]
    assert borrado is True
    assert repo_just.obtener(emp.id, fec) is None  # type: ignore[arg-type]


def test_repositorio_configuracion(db_memoria: sqlite3.Connection) -> None:
    """Verifica la persistencia de parámetros y feriados."""
    repo = RepositorioConfiguracion(db_memoria)

    # 1. Parámetros iniciales
    params = repo.obtener_parametros()
    assert params.hora_entrada == time(8, 0)
    assert params.tolerancia_entrada_min == 10

    # 2. Modificar y guardar
    nuevos = ParametrosJornada(
        hora_entrada=time(7, 30),
        tolerancia_entrada_min=15,
        hora_salida_lunes_jueves=time(16, 30),
        hora_salida_viernes=time(16, 0),
        tolerancia_salida_min=10,
        descuento_almuerzo_min=45,
        umbral_almuerzo_horas=Decimal("4.0"),
    )
    repo.guardar_parametros(nuevos)

    params_recup = repo.obtener_parametros()
    assert params_recup.hora_entrada == time(7, 30)
    assert params_recup.descuento_almuerzo_min == 45

    # 3. Feriados individuales
    fec_feriado = date(2026, 12, 25)
    repo.agregar_feriado(fec_feriado, "Navidad")
    feriados = repo.listar_feriados()
    assert fec_feriado in feriados

    repo.eliminar_feriado(fec_feriado)
    feriados_despues = repo.listar_feriados()
    assert fec_feriado not in feriados_despues

    # 4. Feriados por rango (múltiples días)
    inicio = date(2026, 4, 1)
    fin = date(2026, 4, 5)
    dias_agregados = repo.agregar_rango_feriados(inicio, fin, "Semana Santa")
    assert dias_agregados == 5

    feriados_rango = repo.listar_feriados()
    for dia in range(1, 6):
        assert date(2026, 4, dia) in feriados_rango

    import pytest

    with pytest.raises(ValueError):
        repo.agregar_rango_feriados(fin, inicio, "Invalido")


def test_repositorio_marcajes_y_justificaciones_purga(
    db_memoria: sqlite3.Connection,
) -> None:
    """Verifica el borrado selectivo por mes y borrado total de marcajes y justificaciones."""
    repo_emp = RepositorioEmpleados(db_memoria)
    emp = repo_emp.obtener_o_crear(en_no=101, nombre_por_defecto="ANA LÓPEZ")

    repo_mar = RepositorioMarcajes(db_memoria)
    repo_just = RepositorioJustificaciones(db_memoria)

    # Inserciones en octubre y noviembre
    repo_mar.insertar_masivo(
        [
            (101, "2026-10-05 08:00:00", 1),
            (101, "2026-10-05 17:00:00", 1),
            (101, "2026-11-02 08:00:00", 1),
            (101, "2026-11-02 17:00:00", 1),
        ]
    )
    repo_just.guardar_o_actualizar(
        emp.id,  # type: ignore[arg-type]
        date(2026, 10, 5),
        EstadoAuditoria.JUSTIFICADO,
        "Permiso médico",
    )
    repo_just.guardar_o_actualizar(
        emp.id,  # type: ignore[arg-type]
        date(2026, 11, 2),
        EstadoAuditoria.JUSTIFICADO,
        "Permiso personal",
    )

    # 1. Purgar solo octubre
    marcajes_oct_borrados = repo_mar.eliminar_por_mes(2026, 10)
    assert marcajes_oct_borrados == 2
    just_oct_borradas = repo_just.eliminar_por_mes(2026, 10)
    assert just_oct_borradas == 1

    # Verificar que noviembre se conserva
    agrup_nov = repo_mar.obtener_por_mes_agrupados_por_empleado_y_dia(2026, 11)
    assert 101 in agrup_nov
    just_nov = repo_just.listar_por_mes(2026, 11)
    assert len(just_nov) == 1

    # 2. Purgar todos los restantes
    marcajes_todos = repo_mar.eliminar_todos()
    assert marcajes_todos == 2
    just_todas = repo_just.eliminar_todas()
    assert just_todas == 1
