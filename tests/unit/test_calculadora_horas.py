"""Pruebas unitarias para la calculadora de horas y regla de extremos (RF-3)."""

from datetime import date, datetime, time
from decimal import Decimal

from src.core.calculadora import (
    calcular_horas_jornada,
    calcular_tiempo_retraso_y_extras,
)
from src.core.models import MarcajeCrudo, ParametrosJornada


def test_calculo_cero_marcajes() -> None:
    """Verifica que sin marcajes retorne horas en cero y tiempos nulos."""
    entrada, salida, brutas, netas = calcular_horas_jornada([])
    assert entrada is None
    assert salida is None
    assert brutas == Decimal("0.00")
    assert netas == Decimal("0.00")


def test_calculo_un_solo_marcaje_huerfano() -> None:
    """Verifica que un único marcaje registre entrada pero cero horas calculadas (RF-3)."""
    m = MarcajeCrudo(en_no=1, fecha_hora=datetime(2026, 10, 1, 8, 2, 0))
    entrada, salida, brutas, netas = calcular_horas_jornada([m])
    assert entrada == time(8, 2)
    assert salida is None
    assert brutas == Decimal("0.00")
    assert netas == Decimal("0.00")


def test_calculo_jornada_corta_sin_descuento_almuerzo() -> None:
    """Verifica que jornadas menores a 5 horas no descuenten almuerzo."""
    m1 = MarcajeCrudo(en_no=1, fecha_hora=datetime(2026, 10, 1, 8, 0, 0))
    m2 = MarcajeCrudo(
        en_no=1, fecha_hora=datetime(2026, 10, 1, 12, 0, 0)
    )  # 4 horas exactas

    entrada, salida, brutas, netas = calcular_horas_jornada([m1, m2])
    assert entrada == time(8, 0)
    assert salida == time(12, 0)
    assert brutas == Decimal("4.00")
    assert netas == Decimal("4.00")


def test_calculo_jornada_completa_con_descuento_almuerzo() -> None:
    """Verifica que jornadas >= 5 horas descuenten 60 minutos de almuerzo por defecto."""
    m1 = MarcajeCrudo(en_no=1, fecha_hora=datetime(2026, 10, 1, 8, 0, 0))
    m2 = MarcajeCrudo(
        en_no=1, fecha_hora=datetime(2026, 10, 1, 17, 0, 0)
    )  # 9 horas brutas

    entrada, salida, brutas, netas = calcular_horas_jornada([m1, m2])
    assert entrada == time(8, 0)
    assert salida == time(17, 0)
    assert brutas == Decimal("9.00")
    assert netas == Decimal("8.00")


def test_regla_extremos_ignora_marcajes_intermedios() -> None:
    """Verifica que habiendo 4 o más marcajes en el día, solo computen el primero y el último (RF-3)."""
    m_entrada = MarcajeCrudo(en_no=1, fecha_hora=datetime(2026, 10, 1, 8, 0, 0))
    m_almuerzo_salida = MarcajeCrudo(
        en_no=1, fecha_hora=datetime(2026, 10, 1, 12, 0, 0)
    )
    m_almuerzo_retorno = MarcajeCrudo(
        en_no=1, fecha_hora=datetime(2026, 10, 1, 13, 0, 0)
    )
    m_salida = MarcajeCrudo(
        en_no=1, fecha_hora=datetime(2026, 10, 1, 16, 0, 0)
    )  # 8 horas brutas

    # Pasados en orden arbitrario
    marcajes = [m_almuerzo_retorno, m_entrada, m_salida, m_almuerzo_salida]
    entrada, salida, brutas, netas = calcular_horas_jornada(marcajes)

    assert entrada == time(8, 0)
    assert salida == time(16, 0)
    assert brutas == Decimal("8.00")
    assert netas == Decimal("7.00")


def test_calculo_con_parametros_personalizados() -> None:
    """Verifica el cálculo con configuración personalizada de almuerzo y umbrales (RF-8)."""
    params = ParametrosJornada(
        descuento_almuerzo_min=30,  # 30 minutos (0.50 horas)
        umbral_almuerzo_horas=Decimal("6.0"),
    )
    # 5.5 horas de jornada (no supera el umbral de 6.0h)
    m1 = MarcajeCrudo(en_no=1, fecha_hora=datetime(2026, 10, 1, 8, 0, 0))
    m2 = MarcajeCrudo(en_no=1, fecha_hora=datetime(2026, 10, 1, 13, 30, 0))

    _, _, brutas, netas = calcular_horas_jornada([m1, m2], params)
    assert brutas == Decimal("5.50")
    assert netas == Decimal("5.50")

    # 6.5 horas de jornada (supera el umbral de 6.0h -> descuenta 0.50 horas)
    m3 = MarcajeCrudo(en_no=1, fecha_hora=datetime(2026, 10, 1, 14, 30, 0))
    _, _, brutas2, netas2 = calcular_horas_jornada([m1, m3], params)
    assert brutas2 == Decimal("6.50")
    assert netas2 == Decimal("6.00")


def test_calculo_retraso_desde_8_10_y_horas_extras_despues_de_17_00() -> None:
    """Verifica el cálculo exacto de retraso (desde 08:10) y horas extras (después de 17:00)."""
    fecha_habil = date(2026, 11, 2)  # Lunes

    # 1. Exactamente en límites (08:10:00 y 17:00:00) -> 0 retraso, 0 extras
    seg_ret, hrs_ret, seg_ext, hrs_ext = calcular_tiempo_retraso_y_extras(
        fecha=fecha_habil,
        entrada=time(8, 10, 0),
        salida=time(17, 0, 0),
        total_marcajes=2,
    )
    assert seg_ret == 0
    assert hrs_ret == Decimal("0.00")
    assert seg_ext == 0
    assert hrs_ext == Decimal("0.00")

    # 2. Entrada 08:25 (15 min tarde desde 8:10) y Salida 20:00 (3h extras después de 17:00)
    seg_ret, hrs_ret, seg_ext, hrs_ext = calcular_tiempo_retraso_y_extras(
        fecha=fecha_habil,
        entrada=time(8, 25, 0),
        salida=time(20, 0, 0),
        total_marcajes=2,
    )
    assert seg_ret == 900
    assert hrs_ret == Decimal("0.25")
    assert seg_ext == 10800
    assert hrs_ext == Decimal("3.00")

    # 3. Ingreso tardío en horario extra (18:00 a 20:00) -> solo 2h extras reales, no 3h
    seg_ret, hrs_ret, seg_ext, hrs_ext = calcular_tiempo_retraso_y_extras(
        fecha=fecha_habil,
        entrada=time(18, 0, 0),
        salida=time(20, 0, 0),
        total_marcajes=2,
    )
    assert seg_ext == 7200
    assert hrs_ext == Decimal("2.00")

    # 4. Fin de semana / feriado no cuenta retraso, pero sí extras después de 17:00
    seg_ret, hrs_ret, seg_ext, hrs_ext = calcular_tiempo_retraso_y_extras(
        fecha=date(2026, 11, 7),  # Sábado
        entrada=time(9, 0, 0),
        salida=time(19, 30, 0),
        total_marcajes=2,
        es_dia_no_laborable=True,
    )
    assert seg_ret == 0
    assert hrs_ret == Decimal("0.00")
    assert seg_ext == 9000
    assert hrs_ext == Decimal("2.50")

    # 5. Marcaje huérfano (1 solo marcaje) -> 0 retraso, 0 extras
    seg_ret, hrs_ret, seg_ext, hrs_ext = calcular_tiempo_retraso_y_extras(
        fecha=fecha_habil,
        entrada=time(8, 40, 0),
        salida=None,
        total_marcajes=1,
    )
    assert seg_ret == 0
    assert seg_ext == 0
