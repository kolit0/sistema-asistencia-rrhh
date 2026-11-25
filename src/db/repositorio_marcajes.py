"""Repositorio de persistencia inmutable para marcajes biométricos crudos (T8 / RF-1, RF-6)."""

import sqlite3
from collections import defaultdict
from datetime import date, datetime

from src.core.models import MarcajeCrudo


class RepositorioMarcajes:
    """Acceso a datos inmutables de marcajes biométricos."""

    def __init__(self, conexion: sqlite3.Connection) -> None:
        self.conn = conexion

    def insertar_masivo(self, marcajes: list[tuple[int, str, int]]) -> int:
        """Inserta marcajes crudos de forma idempotente con INSERT OR IGNORE.

        Args:
            marcajes: Lista de tuplas (en_no, fecha_hora_iso, modo).

        Returns:
            Cantidad de nuevos registros insertados efectivamente.
        """
        cursor = self.conn.cursor()
        cursor.execute("SELECT COUNT(*) as total FROM marcajes_crudos;")
        total_antes = cursor.fetchone()["total"]

        cursor.executemany(
            """
            INSERT OR IGNORE INTO marcajes_crudos (en_no, fecha_hora, modo)
            VALUES (?, ?, ?);
            """,
            marcajes,
        )
        self.conn.commit()

        cursor.execute("SELECT COUNT(*) as total FROM marcajes_crudos;")
        total_despues = cursor.fetchone()["total"]
        return total_despues - total_antes

    def obtener_por_mes_agrupados_por_empleado_y_dia(
        self, anio: int, mes: int
    ) -> dict[int, dict[date, list[MarcajeCrudo]]]:
        """Recupera los marcajes del mes y los agrupa jerárquicamente: {en_no: {fecha: [MarcajeCrudo]}}."""
        cursor = self.conn.cursor()
        patron_mes = f"{anio:04d}-{mes:02d}-%"

        cursor.execute(
            """
            SELECT id, en_no, fecha_hora, modo
            FROM marcajes_crudos
            WHERE fecha_hora LIKE ?
            ORDER BY fecha_hora ASC;
            """,
            (patron_mes,),
        )
        filas = cursor.fetchall()

        resultado: dict[int, dict[date, list[MarcajeCrudo]]] = defaultdict(
            lambda: defaultdict(list)
        )

        for f in filas:
            dt = datetime.strptime(f["fecha_hora"], "%Y-%m-%d %H:%M:%S")
            m = MarcajeCrudo(
                id=f["id"],
                en_no=f["en_no"],
                fecha_hora=dt,
                modo=f["modo"],
            )
            resultado[m.en_no][dt.date()].append(m)

        return resultado

    def eliminar_por_mes(self, anio: int, mes: int) -> int:
        """Elimina de forma administrativa los marcajes crudos de un mes y año específicos."""
        cursor = self.conn.cursor()
        patron_mes = f"{anio:04d}-{mes:02d}-%"
        cursor.execute(
            "DELETE FROM marcajes_crudos WHERE fecha_hora LIKE ?;",
            (patron_mes,),
        )
        self.conn.commit()
        return cursor.rowcount

    def eliminar_todos(self) -> int:
        """Elimina de forma administrativa la totalidad de marcajes crudos registrados."""
        cursor = self.conn.cursor()
        cursor.execute("DELETE FROM marcajes_crudos;")
        self.conn.commit()
        return cursor.rowcount
