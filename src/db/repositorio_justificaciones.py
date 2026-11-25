"""Repositorio relacional de auditoría y justificativos de RRHH (T7 / RF-5, RF-6)."""

import sqlite3
from datetime import date, datetime

from src.core.models import EstadoAuditoria, Justificacion


class RepositorioJustificaciones:
    """Acceso a datos de justificaciones manuales de incidencias."""

    def __init__(self, conexion: sqlite3.Connection) -> None:
        self.conn = conexion

    def guardar_o_actualizar(
        self,
        empleado_id: int,
        fecha: date,
        estado: EstadoAuditoria,
        motivo: str,
    ) -> Justificacion:
        """Registra o actualiza una justificación para un empleado en una fecha determinada."""
        motivo_limpio = " ".join(motivo.split()).strip()[:250]
        if estado == EstadoAuditoria.JUSTIFICADO and len(motivo_limpio) < 3:
            raise ValueError(
                "El motivo es obligatorio y debe contener al menos 3 caracteres."
            )

        if estado == EstadoAuditoria.INJUSTIFICADO and not motivo_limpio:
            motivo_limpio = "Sin justificativo"

        fecha_str = fecha.strftime("%Y-%m-%d")
        cursor = self.conn.cursor()
        cursor.execute(
            """
            INSERT INTO justificaciones (empleado_id, fecha, estado, motivo, actualizado_en)
            VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(empleado_id, fecha) DO UPDATE SET
                estado = excluded.estado,
                motivo = excluded.motivo,
                actualizado_en = CURRENT_TIMESTAMP;
            """,
            (empleado_id, fecha_str, estado.value, motivo_limpio),
        )
        self.conn.commit()

        return self.obtener(empleado_id, fecha)  # type: ignore[return-value]

    def eliminar(self, empleado_id: int, fecha: date) -> bool:
        """Elimina la justificación revirtiendo la jornada al estado PENDIENTE."""
        fecha_str = fecha.strftime("%Y-%m-%d")
        cursor = self.conn.cursor()
        cursor.execute(
            "DELETE FROM justificaciones WHERE empleado_id = ? AND fecha = ?;",
            (empleado_id, fecha_str),
        )
        self.conn.commit()
        return cursor.rowcount > 0

    def obtener(self, empleado_id: int, fecha: date) -> Justificacion | None:
        """Busca una justificación por empleado y fecha."""
        fecha_str = fecha.strftime("%Y-%m-%d")
        cursor = self.conn.cursor()
        cursor.execute(
            """
            SELECT id, empleado_id, fecha, estado, motivo
            FROM justificaciones
            WHERE empleado_id = ? AND fecha = ?;
            """,
            (empleado_id, fecha_str),
        )
        fila = cursor.fetchone()
        if fila is None:
            return None

        return Justificacion(
            id=fila["id"],
            empleado_id=fila["empleado_id"],
            fecha=datetime.strptime(fila["fecha"], "%Y-%m-%d").date(),
            estado=EstadoAuditoria(fila["estado"]),
            motivo=fila["motivo"],
        )

    def listar_por_mes(
        self, anio: int, mes: int
    ) -> dict[tuple[int, date], Justificacion]:
        """Recupera todas las justificaciones del mes indexadas por (empleado_id, fecha)."""
        patron_mes = f"{anio:04d}-{mes:02d}-%"
        cursor = self.conn.cursor()
        cursor.execute(
            """
            SELECT id, empleado_id, fecha, estado, motivo
            FROM justificaciones
            WHERE fecha LIKE ?;
            """,
            (patron_mes,),
        )
        filas = cursor.fetchall()
        resultado: dict[tuple[int, date], Justificacion] = {}
        for f in filas:
            fec = datetime.strptime(f["fecha"], "%Y-%m-%d").date()
            resultado[(f["empleado_id"], fec)] = Justificacion(
                id=f["id"],
                empleado_id=f["empleado_id"],
                fecha=fec,
                estado=EstadoAuditoria(f["estado"]),
                motivo=f["motivo"],
            )
        return resultado

    def eliminar_por_mes(self, anio: int, mes: int) -> int:
        """Elimina las justificaciones correspondientes a un mes y año específicos."""
        patron_mes = f"{anio:04d}-{mes:02d}-%"
        cursor = self.conn.cursor()
        cursor.execute("DELETE FROM justificaciones WHERE fecha LIKE ?;", (patron_mes,))
        self.conn.commit()
        return cursor.rowcount

    def eliminar_todas(self) -> int:
        """Elimina la totalidad de justificaciones de la base de datos."""
        cursor = self.conn.cursor()
        cursor.execute("DELETE FROM justificaciones;")
        self.conn.commit()
        return cursor.rowcount
