"""Módulo de cálculo de horas de jornada según la Regla de Extremos y Almuerzo (RF-3)."""

from datetime import time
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
