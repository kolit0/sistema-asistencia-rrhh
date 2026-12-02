"""Repositorio de persistencia relacional para la entidad Empleado (T8 / RF-9)."""

import sqlite3

from src.core.models import CondicionEmpleado, Empleado


class RepositorioEmpleados:
    """Acceso a datos para el catálogo maestro de personal."""

    def __init__(self, conexion: sqlite3.Connection) -> None:
        self.conn = conexion

    def listar_todos(self, solo_activos: bool = False) -> list[Empleado]:
        """Recupera la lista de empleados ordenados por identificador biométrico."""
        cursor = self.conn.cursor()
        query = "SELECT id, en_no, cedula, nombre_completo, condicion, activo FROM empleados"
        if solo_activos:
            query += " WHERE activo = 1"
        query += " ORDER BY en_no ASC;"

        cursor.execute(query)
        filas = cursor.fetchall()
        return [
            Empleado(
                id=f["id"],
                en_no=f["en_no"],
                cedula=f["cedula"],
                nombre_completo=f["nombre_completo"],
                condicion=CondicionEmpleado(f["condicion"]),
                activo=bool(f["activo"]),
            )
            for f in filas
        ]

    def obtener_por_enno(self, en_no: int) -> Empleado | None:
        """Busca un empleado por su ID biométrico."""
        cursor = self.conn.cursor()
        cursor.execute(
            """
            SELECT id, en_no, cedula, nombre_completo, condicion, activo
            FROM empleados WHERE en_no = ?;
            """,
            (en_no,),
        )
        fila = cursor.fetchone()
        if fila is None:
            return None
        return Empleado(
            id=fila["id"],
            en_no=fila["en_no"],
            cedula=fila["cedula"],
            nombre_completo=fila["nombre_completo"],
            condicion=CondicionEmpleado(fila["condicion"]),
            activo=bool(fila["activo"]),
        )

    def obtener_o_crear(
        self,
        en_no: int,
        nombre_por_defecto: str | None = None,
        cedula: str | None = None,
        condicion: CondicionEmpleado = CondicionEmpleado.FIJO,
    ) -> Empleado:
        """Obtiene un empleado o lo crea automáticamente si no existe (RF-9)."""
        emp = self.obtener_por_enno(en_no)
        if emp is not None:
            return emp

        nombre = (
            nombre_por_defecto.strip()
            if nombre_por_defecto and nombre_por_defecto.strip()
            else f"Empleado {en_no}"
        )
        cedula_final = cedula.strip() if cedula and cedula.strip() else str(en_no)
        cursor = self.conn.cursor()
        cursor.execute(
            """
            INSERT INTO empleados (en_no, cedula, nombre_completo, condicion, activo)
            VALUES (?, ?, ?, ?, 1);
            """,
            (en_no, cedula_final, nombre, condicion.value),
        )
        self.conn.commit()
        nuevo_id = cursor.lastrowid
        return Empleado(
            id=nuevo_id,
            en_no=en_no,
            cedula=cedula_final,
            nombre_completo=nombre,
            condicion=condicion,
            activo=True,
        )

    def actualizar(
        self,
        empleado_id: int,
        nombre_completo: str,
        cedula: str | None,
        condicion: CondicionEmpleado | str,
        activo: bool,
    ) -> None:
        """Actualiza la información laboral de un empleado en la base de datos."""
        self.actualizar_lote(
            [(empleado_id, nombre_completo, cedula, condicion, activo)]
        )

    def actualizar_lote(
        self,
        cambios: list[tuple[int, str, str | None, CondicionEmpleado | str, bool]],
    ) -> int:
        """Actualiza múltiples empleados en una única transacción atómica."""
        if not cambios:
            return 0

        registros: list[tuple[str, str | None, str, int, int]] = []
        for empleado_id, nombre_completo, cedula, condicion, activo in cambios:
            nombre_limpio = nombre_completo.strip()
            if not nombre_limpio:
                raise ValueError(
                    "El nombre completo del empleado no puede estar vacío."
                )

            if isinstance(condicion, CondicionEmpleado):
                val_condicion = condicion.value
            elif hasattr(condicion, "value"):
                val_condicion = str(condicion.value)
            else:
                val_condicion = str(condicion)

            registros.append(
                (
                    nombre_limpio,
                    cedula.strip() if cedula and cedula.strip() else None,
                    val_condicion,
                    1 if activo else 0,
                    empleado_id,
                )
            )

        cursor = self.conn.cursor()
        cursor.executemany(
            """
            UPDATE empleados
            SET nombre_completo = ?, cedula = ?, condicion = ?, activo = ?
            WHERE id = ?;
            """,
            registros,
        )
        self.conn.commit()
        return len(registros)
