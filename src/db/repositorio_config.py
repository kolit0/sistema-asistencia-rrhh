"""Repositorio para parámetros de jornada laboral y feriados (T8 / RF-8, RF-10)."""

import sqlite3
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from src.core.models import ParametrosJornada


class RepositorioConfiguracion:
    """Acceso a parámetros de configuración y calendario de feriados."""

    def __init__(self, conexion: sqlite3.Connection) -> None:
        self.conn = conexion

    def obtener_parametros(self) -> ParametrosJornada:
        """Carga los parámetros de jornada configurados en la base de datos."""
        cursor = self.conn.cursor()
        cursor.execute("SELECT clave, valor FROM configuracion_jornada;")
        valores = {f["clave"]: f["valor"] for f in cursor.fetchall()}

        def _parse_time(cadena: str, default: time) -> time:
            try:
                partes = cadena.split(":")
                return time(int(partes[0]), int(partes[1]))
            except (ValueError, IndexError):
                return default

        hora_entrada = _parse_time(valores.get("hora_entrada", ""), time(8, 0))
        hora_salida_lj = _parse_time(
            valores.get("hora_salida_lunes_jueves", ""), time(17, 0)
        )
        hora_salida_vi = _parse_time(
            valores.get("hora_salida_viernes", ""), time(17, 0)
        )

        return ParametrosJornada(
            hora_entrada=hora_entrada,
            tolerancia_entrada_min=int(valores.get("tolerancia_entrada_min", "10")),
            hora_salida_lunes_jueves=hora_salida_lj,
            hora_salida_viernes=hora_salida_vi,
            tolerancia_salida_min=int(valores.get("tolerancia_salida_min", "5")),
            descuento_almuerzo_min=int(valores.get("descuento_almuerzo_min", "60")),
            umbral_almuerzo_horas=Decimal(valores.get("umbral_almuerzo_horas", "5.0")),
        )

    def guardar_parametros(self, params: ParametrosJornada) -> None:
        """Persiste los parámetros de jornada en la base de datos."""
        cursor = self.conn.cursor()
        datos = [
            ("hora_entrada", params.hora_entrada.strftime("%H:%M")),
            ("tolerancia_entrada_min", str(params.tolerancia_entrada_min)),
            (
                "hora_salida_lunes_jueves",
                params.hora_salida_lunes_jueves.strftime("%H:%M"),
            ),
            ("hora_salida_viernes", params.hora_salida_viernes.strftime("%H:%M")),
            ("tolerancia_salida_min", str(params.tolerancia_salida_min)),
            ("descuento_almuerzo_min", str(params.descuento_almuerzo_min)),
            ("umbral_almuerzo_horas", str(params.umbral_almuerzo_horas)),
        ]
        cursor.executemany(
            """
            INSERT INTO configuracion_jornada (clave, valor) VALUES (?, ?)
            ON CONFLICT(clave) DO UPDATE SET valor = excluded.valor;
            """,
            datos,
        )
        self.conn.commit()

    def listar_feriados(self) -> set[date]:
        """Recupera el conjunto de fechas feriadas registradas."""
        cursor = self.conn.cursor()
        cursor.execute("SELECT fecha FROM feriados;")
        filas = cursor.fetchall()
        feriados = set()
        for f in filas:
            try:
                feriados.add(datetime.strptime(f["fecha"], "%Y-%m-%d").date())
            except ValueError:
                continue
        return feriados

    def agregar_rango_feriados(
        self, fecha_inicio: date, fecha_fin: date, descripcion: str
    ) -> int:
        """Registra un rango de días feriados (inclusivo) en el catálogo."""
        if fecha_fin < fecha_inicio:
            raise ValueError(
                "La fecha final debe ser igual o posterior a la fecha inicial."
            )

        cursor = self.conn.cursor()
        actual = fecha_inicio
        dias_agregados = 0
        desc_limpia = descripcion.strip()

        while actual <= fecha_fin:
            cursor.execute(
                """
                INSERT OR REPLACE INTO feriados (fecha, descripcion)
                VALUES (?, ?);
                """,
                (actual.strftime("%Y-%m-%d"), desc_limpia),
            )
            actual += timedelta(days=1)
            dias_agregados += 1

        self.conn.commit()
        return dias_agregados

    def agregar_feriado(self, fecha: date, descripcion: str) -> None:
        """Registra un nuevo día feriado en el catálogo."""
        self.agregar_rango_feriados(fecha, fecha, descripcion)

    def eliminar_feriado(self, fecha: date) -> None:
        """Elimina un día feriado del catálogo."""
        cursor = self.conn.cursor()
        cursor.execute(
            "DELETE FROM feriados WHERE fecha = ?;",
            (fecha.strftime("%Y-%m-%d"),),
        )
        self.conn.commit()
