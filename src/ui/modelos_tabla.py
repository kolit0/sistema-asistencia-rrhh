"""Modelos y DTOs para la visualización de la Matriz Mensual en PySide6 (RF-11)."""

from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from typing import Any

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt
from PySide6.QtGui import QColor

from src.core.detector_incidencias import calcular_resumen_mensual
from src.core.models import (
    Empleado,
    EstadoAuditoria,
    JornadaDiaria,
    ResumenMensualEmpleado,
    TipoIncidencia,
)
from src.ui.estilos import (
    COLOR_INJUSTIFICADO_FONDO,
    COLOR_INJUSTIFICADO_TEXTO,
    COLOR_JUSTIFICADO_FONDO,
    COLOR_JUSTIFICADO_TEXTO,
    COLOR_NO_LABORABLE_FONDO,
    COLOR_NO_LABORABLE_TEXTO,
    COLOR_PENDIENTE_FONDO,
    COLOR_PENDIENTE_TEXTO,
    COLOR_REGULAR_FONDO,
    COLOR_REGULAR_TEXTO,
    COLOR_TEXTO_MUTED,
)


@dataclass
class CeldaDiaDTO:
    """DTO de presentación para una celda de día en la matriz mensual."""

    dia: int
    fecha: date
    empleado_id: int
    empleado_nombre: str
    empleado_cedula: str
    jornada: JornadaDiaria
    es_incidencia: bool
    texto_mostrado: str
    color_fondo: str
    color_texto: str
    tooltip: str


def formatear_horas_a_tiempo(horas: Decimal | float | None) -> str:
    """Convierte horas decimales a formato de tiempo HH:MM (horas y minutos)."""
    if horas is None:
        return "--:--"
    total_minutos = round(float(horas) * 60)
    hrs = total_minutos // 60
    mins = total_minutos % 60
    return f"{hrs:02d}:{mins:02d}"


def formatear_segundos_a_tiempo(segundos: int) -> str:
    """Convierte segundos acumulados a formato de tiempo HH:MM sin error de redondeo."""
    total_minutos = round(max(0, segundos) / 60)
    hrs = total_minutos // 60
    mins = total_minutos % 60
    return f"{hrs:02d}:{mins:02d}"


def _formatear_tiempo_acumulado(segundos: int, horas: Decimal) -> str:
    """Formatea un acumulado de tiempo priorizando segundos exactos y respaldando con Decimal."""
    if segundos > 0:
        return formatear_segundos_a_tiempo(segundos)
    return formatear_horas_a_tiempo(horas)


def crear_celda_dto(empleado: Empleado, jornada: JornadaDiaria) -> CeldaDiaDTO:
    """Construye un CeldaDiaDTO con texto, semántica y colores según el estado de la jornada."""
    es_incidencia = jornada.incidencia_detectada not in (
        TipoIncidencia.REGULAR,
        TipoIncidencia.NO_LABORABLE,
    )

    # 1. Determinar texto a mostrar en formato HH:MM
    if jornada.horas_netas > Decimal("0.00"):
        texto = formatear_horas_a_tiempo(jornada.horas_netas)
    elif jornada.incidencia_detectada == TipoIncidencia.INASISTENCIA:
        texto = "FJ" if jornada.estado_auditoria == EstadoAuditoria.JUSTIFICADO else "F"
    elif jornada.incidencia_detectada == TipoIncidencia.MARCAJE_HUERFANO:
        texto = (
            "MHJ" if jornada.estado_auditoria == EstadoAuditoria.JUSTIFICADO else "MH"
        )
    elif jornada.incidencia_detectada == TipoIncidencia.NO_LABORABLE:
        texto = "-"
    else:
        texto = "00:00"

    # 2. Determinar colores corporativos
    if not es_incidencia:
        if jornada.incidencia_detectada == TipoIncidencia.NO_LABORABLE:
            fondo = COLOR_NO_LABORABLE_FONDO
            color_txt = COLOR_NO_LABORABLE_TEXTO
        else:
            fondo = COLOR_REGULAR_FONDO
            color_txt = COLOR_REGULAR_TEXTO
    else:
        if jornada.estado_auditoria == EstadoAuditoria.JUSTIFICADO:
            fondo = COLOR_JUSTIFICADO_FONDO
            color_txt = COLOR_JUSTIFICADO_TEXTO
        elif jornada.estado_auditoria == EstadoAuditoria.INJUSTIFICADO:
            fondo = COLOR_INJUSTIFICADO_FONDO
            color_txt = COLOR_INJUSTIFICADO_TEXTO
        else:  # PENDIENTE
            fondo = COLOR_PENDIENTE_FONDO
            color_txt = COLOR_PENDIENTE_TEXTO

    # 3. Tooltip informativo
    if jornada.incidencia_detectada == TipoIncidencia.NO_LABORABLE:
        if jornada.fecha > date.today():
            tooltip = (
                f"{empleado.nombre_completo} ({jornada.fecha.strftime('%Y-%m-%d')})\n"
                f"Jornada pendiente / Aún no transcurrida"
            )
        else:
            tooltip = (
                f"{empleado.nombre_completo} ({jornada.fecha.strftime('%Y-%m-%d')})\n"
                f"No Laborable (Fin de semana / Feriado)"
            )
    else:
        entrada_str = (
            jornada.entrada.strftime("%H:%M:%S") if jornada.entrada else "--:--"
        )
        salida_str = jornada.salida.strftime("%H:%M:%S") if jornada.salida else "--:--"
        estado_str = (
            jornada.estado_auditoria.value if jornada.estado_auditoria else "Normal"
        )
        tooltip = (
            f"{empleado.nombre_completo} ({jornada.fecha.strftime('%Y-%m-%d')})\n"
            f"Entrada: {entrada_str} | Salida: {salida_str}\n"
            f"Incidencia: {jornada.incidencia_detectada.value} [{estado_str}]"
        )
        if jornada.segundos_retraso > 0 or jornada.horas_retraso > Decimal("0.00"):
            retraso_str = _formatear_tiempo_acumulado(
                jornada.segundos_retraso, jornada.horas_retraso
            )
            tooltip += f"\nRetraso (desde límite): {retraso_str}"
        if jornada.segundos_extras > 0 or jornada.horas_extras > Decimal("0.00"):
            extras_str = _formatear_tiempo_acumulado(
                jornada.segundos_extras, jornada.horas_extras
            )
            tooltip += f"\nHoras Extras (post salida): {extras_str}"
        if jornada.motivo_justificacion:
            tooltip += f"\nMotivo: {jornada.motivo_justificacion}"

    return CeldaDiaDTO(
        dia=jornada.fecha.day,
        fecha=jornada.fecha,
        empleado_id=empleado.id,
        empleado_nombre=empleado.nombre_completo,
        empleado_cedula=str(empleado.en_no),
        jornada=jornada,
        es_incidencia=es_incidencia,
        texto_mostrado=texto,
        color_fondo=fondo,
        color_texto=color_txt,
        tooltip=tooltip,
    )


@dataclass
class FilaEmpleadoDTO:
    """DTO que encapsula la fila de un empleado, sus días y sus totales de nómina."""

    empleado: Empleado
    dias: dict[int, CeldaDiaDTO]
    resumen: ResumenMensualEmpleado


class MatrizMensualTableModel(QAbstractTableModel):
    """Modelo tabular para QTableView de PySide6 para la matriz mensual de asistencia."""

    def __init__(
        self,
        dias_del_mes: int,
        filas: list[FilaEmpleadoDTO] | None = None,
        anio: int = 2026,
        mes: int = 10,
    ) -> None:
        super().__init__()
        self.dias_del_mes = dias_del_mes
        self.filas: list[FilaEmpleadoDTO] = filas or []
        self.anio = anio
        self.mes = mes

        self.encabezados_base = ["N°", "Cédula / ID", "Empleado"]
        dias_semana_letras = ["L", "M", "M", "J", "V", "S", "D"]
        self.encabezados_dias = []
        for d in range(1, dias_del_mes + 1):
            try:
                fec = date(anio, mes, d)
                letra = dias_semana_letras[fec.weekday()]
                self.encabezados_dias.append(f"{letra} {d:02d}")
            except ValueError:
                self.encabezados_dias.append(f"{d:02d}")
        self.encabezados_resumen = [
            "Total Horas",
            "Días Asistidos",
            "Retardos",
            "Faltas Just.",
            "Faltas Inj.",
            "Total Horas Retraso",
            "Total Horas Extras",
        ]
        self._todos_encabezados = (
            self.encabezados_base + self.encabezados_dias + self.encabezados_resumen
        )
        self.col_inicio_resumen = len(self.encabezados_base) + len(
            self.encabezados_dias
        )

    def rowCount(self, parent: QModelIndex | None = None) -> int:
        return len(self.filas)

    def columnCount(self, parent: QModelIndex | None = None) -> int:
        return len(self._todos_encabezados)

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole) -> Any:
        if not index.isValid() or index.row() >= len(self.filas):
            return None

        fila = self.filas[index.row()]
        col = index.column()

        # Columnas Base (0 a 2: N°, Cédula / ID, Empleado)
        if col < 3:
            if role == Qt.ItemDataRole.DisplayRole:
                if col == 0:
                    return index.row() + 1
                if col == 1:
                    return fila.empleado.en_no
                if col == 2:
                    return fila.empleado.nombre_completo
            elif role == Qt.ItemDataRole.TextAlignmentRole:
                return (
                    Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
                    if col == 2
                    else Qt.AlignmentFlag.AlignCenter
                )
            return None

        # Columnas de Días (3 a 3 + dias_del_mes - 1)
        if 3 <= col < self.col_inicio_resumen:
            dia = col - 3 + 1
            celda = fila.dias.get(dia)
            if not celda:
                if role == Qt.ItemDataRole.DisplayRole:
                    return "-"
                if role == Qt.ItemDataRole.TextAlignmentRole:
                    return Qt.AlignmentFlag.AlignCenter
                return None

            if role == Qt.ItemDataRole.DisplayRole:
                return celda.texto_mostrado
            if role == Qt.ItemDataRole.BackgroundRole:
                return QColor(celda.color_fondo)
            if role == Qt.ItemDataRole.ForegroundRole:
                return QColor(celda.color_texto)
            if role == Qt.ItemDataRole.ToolTipRole:
                return celda.tooltip
            if role == Qt.ItemDataRole.TextAlignmentRole:
                return Qt.AlignmentFlag.AlignCenter
            return None

        # Columnas de Resumen Final
        idx_resumen = col - self.col_inicio_resumen
        if role == Qt.ItemDataRole.DisplayRole:
            if idx_resumen == 0:
                return formatear_horas_a_tiempo(fila.resumen.total_horas_trabajadas)
            if idx_resumen == 1:
                return fila.resumen.dias_asistidos
            if idx_resumen == 2:
                return fila.resumen.retardos_penalizables
            if idx_resumen == 3:
                return fila.resumen.faltas_justificadas
            if idx_resumen == 4:
                return fila.resumen.faltas_injustificadas
            if idx_resumen == 5:
                return _formatear_tiempo_acumulado(
                    fila.resumen.total_segundos_retraso,
                    fila.resumen.total_horas_retraso,
                )
            if idx_resumen == 6:
                return _formatear_tiempo_acumulado(
                    fila.resumen.total_segundos_extras,
                    fila.resumen.total_horas_extras,
                )
        elif role == Qt.ItemDataRole.BackgroundRole:
            if idx_resumen == 5 and (
                fila.resumen.total_segundos_retraso > 0
                or fila.resumen.total_horas_retraso > Decimal("0.00")
            ):
                return QColor(COLOR_INJUSTIFICADO_FONDO)
            if idx_resumen == 6 and (
                fila.resumen.total_segundos_extras > 0
                or fila.resumen.total_horas_extras > Decimal("0.00")
            ):
                return QColor(COLOR_REGULAR_FONDO)
        elif role == Qt.ItemDataRole.ForegroundRole:
            if idx_resumen == 5:
                tiene_retraso = (
                    fila.resumen.total_segundos_retraso > 0
                    or fila.resumen.total_horas_retraso > Decimal("0.00")
                )
                return QColor(
                    COLOR_INJUSTIFICADO_TEXTO if tiene_retraso else COLOR_TEXTO_MUTED
                )
            if idx_resumen == 6:
                tiene_extras = (
                    fila.resumen.total_segundos_extras > 0
                    or fila.resumen.total_horas_extras > Decimal("0.00")
                )
                return QColor(
                    COLOR_REGULAR_TEXTO if tiene_extras else COLOR_TEXTO_MUTED
                )
        elif role == Qt.ItemDataRole.ToolTipRole:
            if idx_resumen == 5:
                txt = _formatear_tiempo_acumulado(
                    fila.resumen.total_segundos_retraso,
                    fila.resumen.total_horas_retraso,
                )
                return (
                    f"Tiempo total de retraso acumulado (a partir del límite de entrada): "
                    f"{txt} ({float(fila.resumen.total_horas_retraso):.2f}h)"
                )
            if idx_resumen == 6:
                txt = _formatear_tiempo_acumulado(
                    fila.resumen.total_segundos_extras,
                    fila.resumen.total_horas_extras,
                )
                return (
                    f"Tiempo total de horas extras acumuladas (después de hora de salida): "
                    f"{txt} ({float(fila.resumen.total_horas_extras):.2f}h)"
                )
        elif role == Qt.ItemDataRole.TextAlignmentRole:
            return (
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
                if idx_resumen in (0, 5, 6)
                else Qt.AlignmentFlag.AlignCenter
            )

        return None

    def headerData(
        self,
        section: int,
        orientation: Qt.Orientation,
        role: int = Qt.ItemDataRole.DisplayRole,
    ) -> Any:
        if (
            orientation == Qt.Orientation.Horizontal
            and role == Qt.ItemDataRole.DisplayRole
            and section < len(self._todos_encabezados)
        ):
            return self._todos_encabezados[section]
        return None

    def obtener_celda_dto(self, row: int, col: int) -> CeldaDiaDTO | None:
        """Retorna el CeldaDiaDTO correspondiente a una celda de día."""
        if 0 <= row < len(self.filas) and 3 <= col < self.col_inicio_resumen:
            dia = col - 3 + 1
            return self.filas[row].dias.get(dia)
        return None

    def obtener_fila_dto(self, row: int) -> FilaEmpleadoDTO | None:
        """Retorna el FilaEmpleadoDTO correspondiente a una fila."""
        if 0 <= row < len(self.filas):
            return self.filas[row]
        return None

    def actualizar_justificacion_celda(
        self, row: int, dia: int, estado: EstadoAuditoria, motivo: str
    ) -> None:
        """Actualiza la justificación de una jornada y recalcula los totales de la fila."""
        if not (0 <= row < len(self.filas)):
            return

        fila = self.filas[row]
        celda_actual = fila.dias.get(dia)
        if not celda_actual:
            return

        # Reconstruir la JornadaDiaria inmutable preservando retrasos y horas extras
        nueva_jornada = replace(
            celda_actual.jornada,
            estado_auditoria=estado,
            motivo_justificacion=motivo,
        )

        nueva_celda = crear_celda_dto(fila.empleado, nueva_jornada)
        fila.dias[dia] = nueva_celda

        # Recalcular totales mensuales
        jornadas_todas = [c.jornada for c in fila.dias.values()]
        fila.resumen = calcular_resumen_mensual(fila.empleado.id, jornadas_todas)

        # Notificar a la vista Qt
        idx_inicio = self.index(row, 0)
        idx_fin = self.index(row, self.columnCount() - 1)
        self.dataChanged.emit(idx_inicio, idx_fin)

    def limpiar_justificacion_celda(self, row: int, dia: int) -> None:
        """Revierte una jornada auditada a PENDIENTE sin motivo."""
        self.actualizar_justificacion_celda(
            row=row,
            dia=dia,
            estado=EstadoAuditoria.PENDIENTE,
            motivo="",
        )
