"""Panel inferior de detalle de jornada e incidencia seleccionada (RF-11)."""

from decimal import Decimal

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.core.models import EstadoAuditoria
from src.ui.modelos_tabla import (
    CeldaDiaDTO,
    formatear_horas_a_tiempo,
    formatear_segundos_a_tiempo,
)


class PanelDetalleJornada(QGroupBox):
    """Componente gráfico que muestra la ficha detallada del día seleccionado y acciones rápidas."""

    solicitar_justificacion = Signal()
    solicitar_reversion = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("Detalle de Jornada Seleccionada", parent)
        self.celda_actual: CeldaDiaDTO | None = None
        self._construir_ui()
        self.limpiar()

    def _construir_ui(self) -> None:
        layout_principal = QVBoxLayout(self)
        layout_principal.setSpacing(10)

        self.lbl_vacio = QLabel(
            "Seleccione una celda en la matriz superior para ver el detalle de la jornada."
        )
        self.lbl_vacio.setStyleSheet("color: #64748B; font-style: italic;")
        layout_principal.addWidget(self.lbl_vacio)

        self.contenedor_datos = QWidget()
        layout_datos = QHBoxLayout(self.contenedor_datos)
        layout_datos.setContentsMargins(0, 0, 0, 0)

        # Columna Izquierda: Datos del Empleado y Horas
        layout_col1 = QFormLayout()
        self.lbl_empleado = QLabel("-")
        self.lbl_fecha = QLabel("-")
        self.lbl_horas = QLabel("-")

        layout_col1.addRow("Empleado:", self.lbl_empleado)
        layout_col1.addRow("Fecha:", self.lbl_fecha)
        layout_col1.addRow("Horas Reales:", self.lbl_horas)
        layout_datos.addLayout(layout_col1, stretch=1)

        # Columna Central: Incidencia y Estado
        layout_col2 = QFormLayout()
        self.lbl_incidencia = QLabel("-")
        self.lbl_estado = QLabel("-")
        self.lbl_motivo = QLabel("-")
        self.lbl_motivo.setWordWrap(True)

        layout_col2.addRow("Incidencia:", self.lbl_incidencia)
        layout_col2.addRow("Estado:", self.lbl_estado)
        layout_col2.addRow("Motivo:", self.lbl_motivo)
        layout_datos.addLayout(layout_col2, stretch=2)

        # Columna Derecha: Botones de Acción
        layout_botones = QVBoxLayout()
        self.btn_justificar = QPushButton("Justificar / Auditar Incidencia")
        self.btn_justificar.clicked.connect(self.solicitar_justificacion.emit)

        self.btn_revertir = QPushButton("Limpiar / Revertir")
        self.btn_revertir.setObjectName("btn_secundario")
        self.btn_revertir.clicked.connect(self.solicitar_reversion.emit)

        layout_botones.addWidget(self.btn_justificar)
        layout_botones.addWidget(self.btn_revertir)
        layout_botones.addStretch()
        layout_datos.addLayout(layout_botones, stretch=1)

        layout_principal.addWidget(self.contenedor_datos)

    def mostrar_celda(self, celda: CeldaDiaDTO | None) -> None:
        """Actualiza los campos del panel con los datos de la celda seleccionada."""
        self.celda_actual = celda
        if celda is None:
            self.limpiar()
            return

        self.lbl_vacio.setVisible(False)
        self.contenedor_datos.setVisible(True)

        self.lbl_empleado.setText(
            f"<b>{celda.empleado_nombre}</b> ({celda.empleado_cedula})"
        )
        self.lbl_fecha.setText(
            f"{celda.fecha.strftime('%Y-%m-%d')} ({celda.fecha.strftime('%A')})"
        )

        entrada_txt = (
            celda.jornada.entrada.strftime("%H:%M:%S")
            if celda.jornada.entrada
            else "--:--"
        )
        salida_txt = (
            celda.jornada.salida.strftime("%H:%M:%S")
            if celda.jornada.salida
            else "--:--"
        )
        netas_tiempo = formatear_horas_a_tiempo(celda.jornada.horas_netas)
        partes_horas = [
            f"Entrada: {entrada_txt}",
            f"Salida: {salida_txt}",
            f"Netas: {netas_tiempo} ({float(celda.jornada.horas_netas):.2f}h)",
        ]
        if celda.jornada.segundos_retraso > 0 or celda.jornada.horas_retraso > Decimal(
            "0.00"
        ):
            ret_txt = (
                formatear_segundos_a_tiempo(celda.jornada.segundos_retraso)
                if celda.jornada.segundos_retraso > 0
                else formatear_horas_a_tiempo(celda.jornada.horas_retraso)
            )
            partes_horas.append(
                f"<span style='color: #991B1B; font-weight: bold;'>Retraso: {ret_txt}</span>"
            )
        if celda.jornada.segundos_extras > 0 or celda.jornada.horas_extras > Decimal(
            "0.00"
        ):
            ext_txt = (
                formatear_segundos_a_tiempo(celda.jornada.segundos_extras)
                if celda.jornada.segundos_extras > 0
                else formatear_horas_a_tiempo(celda.jornada.horas_extras)
            )
            partes_horas.append(
                f"<span style='color: #065F46; font-weight: bold;'>Extras: {ext_txt}</span>"
            )
        self.lbl_horas.setText(" | ".join(partes_horas))

        self.lbl_incidencia.setText(
            f"<b>{celda.jornada.incidencia_detectada.value}</b>"
        )

        estado_val = (
            celda.jornada.estado_auditoria.value
            if celda.jornada.estado_auditoria
            else "Normal"
        )
        color_estado = celda.color_texto
        self.lbl_estado.setText(
            f"<span style='color: {color_estado}; font-weight: bold;'>{estado_val}</span>"
        )

        motivo_val = celda.jornada.motivo_justificacion or "Ninguno registrado"
        self.lbl_motivo.setText(f"<i>{motivo_val}</i>")

        # Configurar botones para permitir justificar o auditar cualquier jornada seleccionada
        self.btn_justificar.setEnabled(True)
        self.btn_revertir.setEnabled(
            celda.jornada.estado_auditoria
            in (EstadoAuditoria.JUSTIFICADO, EstadoAuditoria.INJUSTIFICADO)
        )

    def limpiar(self) -> None:
        """Restablece el panel a su estado inicial vacío."""
        self.celda_actual = None
        self.lbl_vacio.setVisible(True)
        self.contenedor_datos.setVisible(False)
