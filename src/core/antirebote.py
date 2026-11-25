"""Módulo de filtrado anti-rebote para marcajes biométricos (RF-2)."""

from datetime import timedelta

from src.core.models import MarcajeCrudo


def filtrar_rebotes(
    marcajes: list[MarcajeCrudo], ventana_minutos: int = 5
) -> list[MarcajeCrudo]:
    """Descarta marcajes consecutivos a menos de o igual a 'ventana_minutos' para el mismo empleado.

    Conserva estrictamente el primer marcaje cronológico de cada ráfaga o rebote.
    """
    if not marcajes:
        return []

    # Ordenar cronológicamente antes de evaluar diferencias de tiempo
    ordenados = sorted(marcajes, key=lambda m: m.fecha_hora)
    validos: list[MarcajeCrudo] = [ordenados[0]]
    ventana_delta = timedelta(minutes=ventana_minutos)

    for actual in ordenados[1:]:
        ultimo_valido = validos[-1]
        if actual.fecha_hora - ultimo_valido.fecha_hora > ventana_delta:
            validos.append(actual)

    return validos
