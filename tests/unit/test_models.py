"""Pruebas unitarias de las entidades y modelos de dominio (T1)."""

from dataclasses import FrozenInstanceError
from datetime import date, datetime, time
from decimal import Decimal

import pytest

from src.core.models import (
    CondicionEmpleado,
    Empleado,
    EstadoAuditoria,
    JornadaDiaria,
    Justificacion,
    MarcajeCrudo,
    ParametrosJornada,
    TipoIncidencia,
)


def test_empleado_instanciacion_valida() -> None:
    """Verifica que un empleado con datos válidos se instancie correctamente."""
    emp = Empleado(
        id=1,
        en_no=10,
        nombre_completo="MARÍA RODRÍGUEZ",
        cedula="V-98765432",
        condicion=CondicionEmpleado.EVENTUAL,
        activo=True,
    )
    assert emp.en_no == 10
    assert emp.nombre_completo == "MARÍA RODRÍGUEZ"
    assert emp.condicion == CondicionEmpleado.EVENTUAL
    assert emp.activo is True


def test_empleado_invalido_en_no_cero_o_negativo() -> None:
    """Valida que no se permitan identificadores biométricos menores o iguales a 0."""
    with pytest.raises(ValueError, match="en_no"):
        Empleado(id=1, en_no=0, nombre_completo="JUAN SOTO")

    with pytest.raises(ValueError, match="en_no"):
        Empleado(id=1, en_no=-5, nombre_completo="JUAN SOTO")


def test_empleado_invalido_nombre_vacio() -> None:
    """Valida que no se permita registrar empleados con nombre vacío o solo espacios."""
    with pytest.raises(ValueError, match="nombre completo"):
        Empleado(id=1, en_no=1, nombre_completo="   ")


def test_empleado_inmutabilidad() -> None:
    """Verifica que las entidades sean inmutables (frozen)."""
    emp = Empleado(id=1, en_no=5, nombre_completo="ANA DÍAZ")
    with pytest.raises(FrozenInstanceError):
        emp.nombre_completo = "OTRO NOMBRE"  # type: ignore[misc]


def test_marcaje_crudo_valido_e_invalido() -> None:
    """Verifica la creación e inmutabilidad de los marcajes crudos."""
    marcaje = MarcajeCrudo(en_no=12, fecha_hora=datetime(2026, 10, 1, 8, 0, 0))
    assert marcaje.en_no == 12
    assert marcaje.modo == 1

    with pytest.raises(ValueError, match="en_no"):
        MarcajeCrudo(en_no=0, fecha_hora=datetime.now())


def test_justificacion_valida_y_validaciones() -> None:
    """Verifica las reglas de negocio del justificativo (RF-5, RF-6)."""
    # 1. Justificado con motivo válido
    just = Justificacion(
        empleado_id=1,
        fecha=date(2026, 10, 15),
        estado=EstadoAuditoria.JUSTIFICADO,
        motivo="Reposo médico avalado por especialista",
    )
    assert just.estado == EstadoAuditoria.JUSTIFICADO
    assert just.motivo == "Reposo médico avalado por especialista"

    # 2. Injustificado con motivo opcional o corto
    injust = Justificacion(
        empleado_id=1,
        fecha=date(2026, 10, 16),
        estado=EstadoAuditoria.INJUSTIFICADO,
        motivo="Sin soporte",
    )
    assert injust.estado == EstadoAuditoria.INJUSTIFICADO

    # 3. Error si empleado_id <= 0
    with pytest.raises(ValueError, match="empleado_id"):
        Justificacion(
            empleado_id=0,
            fecha=date(2026, 10, 15),
            estado=EstadoAuditoria.JUSTIFICADO,
            motivo="Motivo válido",
        )

    # 4. Error si JUSTIFICADO tiene motivo < 3 caracteres útiles
    with pytest.raises(ValueError, match="al menos 3 caracteres útiles"):
        Justificacion(
            empleado_id=1,
            fecha=date(2026, 10, 15),
            estado=EstadoAuditoria.JUSTIFICADO,
            motivo="   ab   ",
        )

    # 5. Error si motivo excede 250 caracteres
    with pytest.raises(ValueError, match="250 caracteres"):
        Justificacion(
            empleado_id=1,
            fecha=date(2026, 10, 15),
            estado=EstadoAuditoria.JUSTIFICADO,
            motivo="A" * 251,
        )


def test_parametros_jornada_valores_defecto() -> None:
    """Verifica los umbrales oficiales por defecto según la especificación (RF-8)."""
    params = ParametrosJornada()
    assert params.hora_entrada == time(8, 0)
    assert params.tolerancia_entrada_min == 10
    assert params.hora_salida_lunes_jueves == time(17, 0)
    assert params.hora_salida_viernes == time(17, 0)
    assert params.hora_salida == time(17, 0)
    assert params.tolerancia_salida_min == 5
    assert params.descuento_almuerzo_min == 60
    assert params.umbral_almuerzo_horas == Decimal("5.0")


def test_jornada_diaria_modelo() -> None:
    """Verifica la estructura de consolidación de jornada diaria."""
    jornada = JornadaDiaria(
        empleado_id=1,
        fecha=date(2026, 10, 1),
        entrada=time(8, 5),
        salida=time(17, 0),
        horas_brutas=Decimal("8.92"),
        horas_netas=Decimal("7.92"),
        incidencia_detectada=TipoIncidencia.REGULAR,
        estado_auditoria=EstadoAuditoria.JUSTIFICADO,
        motivo_justificacion="Puntual",
    )
    assert jornada.horas_netas == Decimal("7.92")
    assert jornada.incidencia_detectada == TipoIncidencia.REGULAR
