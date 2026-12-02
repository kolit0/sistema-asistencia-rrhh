"""Módulo de cálculo de horas de jornada, retrasos y horas extras (RF-3)."""

from datetime import date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal

from src.core.models import MarcajeCrudo, ParametrosJornada


def calcular_horas_jornada(
    marcajes_validos: list[MarcajeCrudo],
    parametros: ParametrosJornada | None = None,
) -> tuple[time | None, time | None, Decimal, Decimal]:
    """Calcula Entrada, Salida, Horas Brutas y Horas Netas a partir de marcajes post anti-rebote.

    Reglas:
    - 0 marcajes: entrada=None, salida=None, brutas=0.00, netas=0.00
    - 1 marcaje: entrada=hora_marcaje, salida=None, brutas=0.00, netas=0.00 (Huérfano)
    - >=2 marcajes: entrada=MIN, salida=MAX (extremos).
      Si brutas >= umbral_almuerzo, descuenta el tiempo de almuerzo configurado.

    Retorna: (entrada, salida, horas_brutas, horas_netas)
    """
    params = parametros or ParametrosJornada()

    if not marcajes_validos:
        return None, None, Decimal("0.00"), Decimal("0.00")

    if len(marcajes_validos) == 1:
        return (
            marcajes_validos[0].fecha_hora.time(),
            None,
            Decimal("0.00"),
            Decimal("0.00"),
        )

    # Regla de extremos: ordenar y tomar el primer y último marcaje
    ordenados = sorted(marcajes_validos, key=lambda m: m.fecha_hora)
    primer_marcaje = ordenados[0].fecha_hora
    ultimo_marcaje = ordenados[-1].fecha_hora

    entrada = primer_marcaje.time()
    salida = ultimo_marcaje.time()

    segundos_brutos = max(0.0, (ultimo_marcaje - primer_marcaje).total_seconds())
    horas_decimal = Decimal(str(segundos_brutos)) / Decimal(3600)
    horas_brutas = horas_decimal.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    # Deducción condicional de tiempo de almuerzo
    if horas_brutas >= params.umbral_almuerzo_horas:
        descuento_horas = (
            Decimal(str(params.descuento_almuerzo_min)) / Decimal(60)
        ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        horas_netas = max(Decimal("0.00"), horas_brutas - descuento_horas)
    else:
        horas_netas = horas_brutas

    return entrada, salida, horas_brutas, horas_netas


def calcular_tiempo_retraso_y_extras(
    fecha: date,
    entrada: time | None,
    salida: time | None,
    total_marcajes: int,
    es_dia_no_laborable: bool = False,
    parametros: ParametrosJornada | None = None,
) -> tuple[int, Decimal, int, Decimal]:
    """Calcula el tiempo exacto de retraso y de horas extras para una jornada.

    Reglas de negocio:
    - Requiere jornada cerrada con entrada y salida (>= 2 marcajes válidos).
    - Retraso: Solo aplica en días laborables (lunes a viernes no feriados).
      Empieza a contar a partir del límite oficial de entrada
      (hora_entrada + tolerancia_entrada_min, por defecto 08:10:00).
    - Horas Extras: Empieza a contar exactamente después de la hora oficial de salida
      (por defecto 17:00:00 / 5:00 PM). Se acota con max(entrada, hora_oficial_salida)
      para reflejar exclusivamente el tiempo trabajado posterior a la salida oficial.

    Retorna: (segundos_retraso, horas_retraso, segundos_extras, horas_extras)
    """
    params = parametros or ParametrosJornada()

    if total_marcajes < 2 or entrada is None or salida is None:
        return 0, Decimal("0.00"), 0, Decimal("0.00")

    dt_entrada = datetime.combine(fecha, entrada)
    dt_salida = datetime.combine(fecha, salida)

    # 1. Retraso a partir del límite de entrada (ej. 08:10:00) en días laborables
    segundos_retraso = 0
    if not es_dia_no_laborable:
        dt_limite_entrada = datetime.combine(fecha, params.hora_entrada) + timedelta(
            minutes=params.tolerancia_entrada_min
        )
        if dt_entrada > dt_limite_entrada:
            segundos_retraso = int((dt_entrada - dt_limite_entrada).total_seconds())

    # 2. Horas extras exactamente después de la hora oficial de salida (ej. 17:00:00)
    segundos_extras = 0
    hora_oficial_salida = (
        params.hora_salida_viernes
        if fecha.weekday() == 4
        else params.hora_salida_lunes_jueves
    )
    dt_inicio_extras = datetime.combine(fecha, hora_oficial_salida)
    if dt_salida > dt_inicio_extras:
        dt_base_extras = max(dt_entrada, dt_inicio_extras)
        if dt_salida > dt_base_extras:
            segundos_extras = int((dt_salida - dt_base_extras).total_seconds())

    horas_retraso = (Decimal(segundos_retraso) / Decimal(3600)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    horas_extras = (Decimal(segundos_extras) / Decimal(3600)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )

    return segundos_retraso, horas_retraso, segundos_extras, horas_extras
