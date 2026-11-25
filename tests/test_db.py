"""Pruebas de integración entre base de datos, anti-rebote y cálculo de jornada (T2)."""

import sqlite3
from datetime import datetime
from decimal import Decimal

from src.core.antirebote import filtrar_rebotes
from src.core.calculadora import calcular_horas_jornada
from src.core.models import MarcajeCrudo, ParametrosJornada


def test_db_marcajes_inmutables_y_filtro_antirebote(
    db_memoria: sqlite3.Connection,
) -> None:
    """Verifica que SQLite conserve todos los marcajes crudos y que el dominio aplique anti-rebote sin alterar la BD."""
    # 1. Registrar empleado
    db_memoria.execute(
        "INSERT INTO empleados (en_no, nombre_completo) VALUES (?, ?);",
        (101, "CARLOS PÉREZ"),
    )

    # 2. Insertar marcajes con rebotes (ráfagas a menos de 5 min)
    fechas_horas = [
        "2026-10-05 07:58:10",  # Entrada 1 (Válido)
        "2026-10-05 07:59:05",  # Rebote a los 55 seg (Debe filtrarse en dominio)
        "2026-10-05 08:01:20",  # Rebote a los 3 min (Debe filtrarse en dominio)
        "2026-10-05 12:05:00",  # Marcaje intermedio mediodía (Válido post anti-rebote)
        "2026-10-05 17:02:10",  # Salida 1 (Válido)
        "2026-10-05 17:03:00",  # Rebote salida a los 50 seg (Debe filtrarse en dominio)
    ]

    for fh in fechas_horas:
        db_memoria.execute(
            "INSERT INTO marcajes_crudos (en_no, fecha_hora) VALUES (?, ?);",
            (101, fh),
        )

    # 3. La base de datos debe contener los 6 marcajes intactos (Principio 1 de la Constitución)
    cursor = db_memoria.execute(
        "SELECT fecha_hora FROM marcajes_crudos WHERE en_no = 101 ORDER BY fecha_hora ASC;"
    )
    filas = cursor.fetchall()
    assert len(filas) == 6

    # 4. Convertir a entidades de dominio y aplicar anti-rebote
    marcajes_dominio = [
        MarcajeCrudo(en_no=101, fecha_hora=datetime.fromisoformat(f["fecha_hora"]))
        for f in filas
    ]
    marcajes_filtrados = filtrar_rebotes(marcajes_dominio, ventana_minutos=5)

    # Deben quedar 3 marcajes válidos: 07:58:10, 12:05:00, 17:02:10
    assert len(marcajes_filtrados) == 3
    assert marcajes_filtrados[0].fecha_hora == datetime(2026, 10, 5, 7, 58, 10)
    assert marcajes_filtrados[1].fecha_hora == datetime(2026, 10, 5, 12, 5, 0)
    assert marcajes_filtrados[2].fecha_hora == datetime(2026, 10, 5, 17, 2, 10)


def test_db_calculo_horas_extremos_con_descuento_almuerzo(
    db_memoria: sqlite3.Connection,
) -> None:
    """Verifica el cálculo de horas brutas y netas a partir de marcajes consultados de la BD."""
    db_memoria.execute(
        "INSERT INTO empleados (en_no, nombre_completo) VALUES (?, ?);",
        (102, "MARÍA RODRÍGUEZ"),
    )

    # Marcajes para jornada de 9 horas (08:00 a 17:00 con marcaje intermedio a las 12:30)
    db_memoria.execute(
        "INSERT INTO marcajes_crudos (en_no, fecha_hora) VALUES (102, '2026-10-06 08:00:00');"
    )
    db_memoria.execute(
        "INSERT INTO marcajes_crudos (en_no, fecha_hora) VALUES (102, '2026-10-06 12:30:00');"
    )
    db_memoria.execute(
        "INSERT INTO marcajes_crudos (en_no, fecha_hora) VALUES (102, '2026-10-06 17:00:00');"
    )

    cursor = db_memoria.execute(
        "SELECT fecha_hora FROM marcajes_crudos WHERE en_no = 102 ORDER BY fecha_hora ASC;"
    )
    marcajes = [
        MarcajeCrudo(en_no=102, fecha_hora=datetime.fromisoformat(f["fecha_hora"]))
        for f in cursor.fetchall()
    ]

    validos = filtrar_rebotes(marcajes, ventana_minutos=5)
    params = ParametrosJornada(
        descuento_almuerzo_min=60, umbral_almuerzo_horas=Decimal("5.0")
    )
    entrada, salida, brutas, netas = calcular_horas_jornada(validos, params)

    assert entrada == datetime(2026, 10, 6, 8, 0).time()
    assert salida == datetime(2026, 10, 6, 17, 0).time()
    assert brutas == Decimal("9.00")
    # 9.00 brutas - 1.00 hora de almuerzo = 8.00 netas
    assert netas == Decimal("8.00")
