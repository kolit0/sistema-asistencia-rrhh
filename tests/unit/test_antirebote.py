"""Pruebas unitarias aisladas para el filtro anti-rebote (RF-2)."""

from datetime import datetime

from src.core.antirebote import filtrar_rebotes
from src.core.models import MarcajeCrudo


def test_antirebote_lista_vacia() -> None:
    """Verifica que una lista vacía retorne lista vacía."""
    assert filtrar_rebotes([]) == []


def test_antirebote_un_solo_marcaje() -> None:
    """Verifica que un único marcaje se conserve íntegro."""
    m = MarcajeCrudo(en_no=1, fecha_hora=datetime(2026, 10, 1, 8, 0, 0))
    resultado = filtrar_rebotes([m])
    assert resultado == [m]


def test_antirebote_filtra_consecutivos_menores_o_iguales_a_5_minutos() -> None:
    """Verifica que ráfagas de marcajes <= 5 minutos descarten los rebotes y conserven el primero."""
    m1 = MarcajeCrudo(en_no=1, fecha_hora=datetime(2026, 10, 1, 8, 0, 0))
    m2 = MarcajeCrudo(
        en_no=1, fecha_hora=datetime(2026, 10, 1, 8, 1, 30)
    )  # +1m 30s -> descartado
    m3 = MarcajeCrudo(
        en_no=1, fecha_hora=datetime(2026, 10, 1, 8, 5, 0)
    )  # Exactamente +5m -> descartado (<= 5 min)
    m4 = MarcajeCrudo(
        en_no=1, fecha_hora=datetime(2026, 10, 1, 8, 5, 1)
    )  # +5m 1s -> válido

    resultado = filtrar_rebotes([m1, m2, m3, m4], ventana_minutos=5)
    assert len(resultado) == 2
    assert resultado[0] == m1
    assert resultado[1] == m4


def test_antirebote_ordena_cronologicamente_antes_de_filtrar() -> None:
    """Verifica que marcajes desordenados se ordenen antes de calcular diferencias temporales."""
    m_tarde = MarcajeCrudo(en_no=1, fecha_hora=datetime(2026, 10, 1, 17, 0, 0))
    m_temprano = MarcajeCrudo(en_no=1, fecha_hora=datetime(2026, 10, 1, 8, 0, 0))
    m_rebote_temprano = MarcajeCrudo(en_no=1, fecha_hora=datetime(2026, 10, 1, 8, 2, 0))

    resultado = filtrar_rebotes(
        [m_tarde, m_rebote_temprano, m_temprano], ventana_minutos=5
    )
    assert len(resultado) == 2
    assert resultado[0] == m_temprano
    assert resultado[1] == m_tarde
