"""Diálogo modal para auditar y registrar justificativos de incidencias (RF-5)."""

from typing import cast

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QRadioButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from src.core.models import EstadoAuditoria
from src.ui.estilos import COLOR_PRIMARIO
from src.ui.modelos_tabla import CeldaDiaDTO


class DialogoJustificacion(QDialog):
    """Diálogo modal para auditar una incidencia biométrica con validación en caliente."""

    def __init__(self, celda_dto: CeldaDiaDTO, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.celda_dto = celda_dto
        self.fue_revertido = False

        self.setWindowTitle(
            f"Auditoría de Incidencia — {celda_dto.empleado_nombre} ({celda_dto.fecha})"
        )
        self.setFixedWidth(540)
        self.setModal(True)

        self._construir_ui()
        self._cargar_datos_iniciales()
        self.validar_formulario()

    def _construir_ui(self) -> None:
        layout_principal = QVBoxLayout(self)
        layout_principal.setSpacing(14)

        # 1. Ficha informativa de la incidencia
        lbl_titulo = QLabel("Información de la Jornada")
        lbl_titulo.setStyleSheet(
            f"font-weight: bold; font-size: 13px; color: {COLOR_PRIMARIO};"
        )
        layout_principal.addWidget(lbl_titulo)

        layout_info = QFormLayout()
        layout_info.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        entrada_txt = (
            self.celda_dto.jornada.entrada.strftime("%H:%M:%S")
            if self.celda_dto.jornada.entrada
            else "--:--"
        )
        salida_txt = (
            self.celda_dto.jornada.salida.strftime("%H:%M:%S")
            if self.celda_dto.jornada.salida
            else "--:--"
        )

        layout_info.addRow(
            "Empleado:",
            QLabel(
                f"{self.celda_dto.empleado_nombre} ({self.celda_dto.empleado_cedula})"
            ),
        )
        layout_info.addRow(
            "Fecha:",
            QLabel(
                f"{self.celda_dto.fecha.strftime('%Y-%m-%d')} ({self.celda_dto.fecha.strftime('%A')})"
            ),
        )
        layout_info.addRow(
            "Incidencia:",
            QLabel(f"<b>{self.celda_dto.jornada.incidencia_detectada.value}</b>"),
        )
        layout_info.addRow(
            "Horas Reales:", QLabel(f"Entrada: {entrada_txt} | Salida: {salida_txt}")
        )
        layout_principal.addLayout(layout_info)

        # 2. Selector de Estado de Auditoría
        lbl_estado = QLabel("Decisión de Auditoría (*):")
        lbl_estado.setStyleSheet("font-weight: bold;")
        layout_principal.addWidget(lbl_estado)

        self.rb_justificado = QRadioButton("Justificado (Exonera descuento en nómina)")
        self.rb_injustificado = QRadioButton(
            "Injustificado (Aplica penalización / descuento)"
        )

        self.grupo_estado = QButtonGroup(self)
        self.grupo_estado.addButton(self.rb_justificado, 1)
        self.grupo_estado.addButton(self.rb_injustificado, 2)
        self.grupo_estado.idToggled.connect(lambda: self.validar_formulario())

        layout_principal.addWidget(self.rb_justificado)
        layout_principal.addWidget(self.rb_injustificado)

        # 3. Campo de Motivo con contador
        lbl_motivo = QLabel(
            "Motivo / Observación (* Obligatorio para Justificado, mín. 3 caracteres):"
        )
        lbl_motivo.setStyleSheet("font-weight: bold;")
        layout_principal.addWidget(lbl_motivo)

        self.txt_motivo = QTextEdit()
        self.txt_motivo.setPlaceholderText(
            "Ej. Presentó reposo médico avalado por especialista o constancia de servicio público..."
        )
        self.txt_motivo.setFixedHeight(85)
        self.txt_motivo.textChanged.connect(self.validar_formulario)
        layout_principal.addWidget(self.txt_motivo)

        layout_contador = QHBoxLayout()
        self.lbl_error = QLabel("")
        self.lbl_error.setStyleSheet("color: #DC2626; font-size: 11px;")
        self.lbl_contador = QLabel("Caracteres: 0 / 250")
        self.lbl_contador.setStyleSheet("color: #64748B; font-size: 11px;")
        layout_contador.addWidget(self.lbl_error)
        layout_contador.addStretch()
        layout_contador.addWidget(self.lbl_contador)
        layout_principal.addLayout(layout_contador)

        # 4. Botones de acción
        layout_botones = QHBoxLayout()
        self.btn_revertir = QPushButton("Limpiar / Revertir")
        self.btn_revertir.setObjectName("btn_secundario")
        self.btn_revertir.clicked.connect(self.on_revertir_click)
        layout_botones.addWidget(self.btn_revertir)

        layout_botones.addStretch()

        self.btn_cancelar = QPushButton("Cancelar")
        self.btn_cancelar.setObjectName("btn_secundario")
        self.btn_cancelar.clicked.connect(self.reject)
        layout_botones.addWidget(self.btn_cancelar)

        self.btn_guardar = QPushButton("Guardar Justificación")
        self.btn_guardar.clicked.connect(self.accept)
        layout_botones.addWidget(self.btn_guardar)

        layout_principal.addLayout(layout_botones)

    def _cargar_datos_iniciales(self) -> None:
        """Carga el estado y motivo previos si ya habían sido registrados."""
        jornada = self.celda_dto.jornada
        if jornada.estado_auditoria == EstadoAuditoria.INJUSTIFICADO:
            self.rb_injustificado.setChecked(True)
            self.btn_revertir.setVisible(True)
        elif jornada.estado_auditoria == EstadoAuditoria.JUSTIFICADO:
            self.rb_justificado.setChecked(True)
            self.btn_revertir.setVisible(True)
        else:  # PENDIENTE
            self.rb_justificado.setChecked(True)
            self.btn_revertir.setVisible(False)

        if jornada.motivo_justificacion:
            self.txt_motivo.setPlainText(jornada.motivo_justificacion)

    def validar_formulario(self) -> None:
        """Valida en caliente el formulario según el estado seleccionado (RF-5)."""
        texto_crudo = self.txt_motivo.toPlainText()
        texto_limpio = texto_crudo.strip()
        num_caracteres = len(texto_crudo)

        self.lbl_contador.setText(f"Caracteres: {num_caracteres} / 250")

        if num_caracteres > 250:
            self.btn_guardar.setEnabled(False)
            self.lbl_error.setText("El motivo no puede exceder los 250 caracteres.")
            return

        if self.rb_justificado.isChecked():
            if len(texto_limpio) < 3:
                self.btn_guardar.setEnabled(False)
                self.lbl_error.setText(
                    "El motivo debe tener al menos 3 caracteres útiles."
                )
            else:
                self.btn_guardar.setEnabled(True)
                self.lbl_error.setText("")
        else:  # INJUSTIFICADO
            self.btn_guardar.setEnabled(True)
            self.lbl_error.setText("")

    def on_revertir_click(self) -> None:
        """Marca el diálogo para reversión y cierra."""
        self.fue_revertido = True
        self.accept()

    def obtener_resultado(self) -> tuple[EstadoAuditoria, str]:
        """Retorna la tupla (EstadoAuditoria, motivo) seleccionada."""
        estado = (
            EstadoAuditoria.JUSTIFICADO
            if self.rb_justificado.isChecked()
            else EstadoAuditoria.INJUSTIFICADO
        )
        motivo = cast(str, self.txt_motivo.toPlainText().strip() or "Sin justificativo")
        return estado, motivo
