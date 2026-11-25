"""Diálogo modal para la gestión del Directorio de Personal (RF-9)."""

import sqlite3

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from src.core.models import CondicionEmpleado, Empleado
from src.db.repositorio_empleados import RepositorioEmpleados
from src.ui.estilos import ESTILO_GLOBAL_QSS


class DialogoDirectorio(QDialog):
    """Permite auditar y actualizar la información de personal de nómina."""

    def __init__(
        self, conexion: sqlite3.Connection, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.conn = conexion
        self.repo = RepositorioEmpleados(conexion)
        self.empleados: list[Empleado] = []
        self.empleado_seleccionado: Empleado | None = None

        self.setWindowTitle("Directorio de Personal — Asia-Teco S500CD")
        self.resize(750, 520)
        self.setStyleSheet(ESTILO_GLOBAL_QSS)

        self._construir_ui()
        self._cargar_empleados()

    def _construir_ui(self) -> None:
        layout_principal = QVBoxLayout(self)
        layout_principal.setSpacing(12)

        # 1. Tabla de Empleados
        self.tabla = QTableWidget()
        self.tabla.setColumnCount(4)
        self.tabla.setHorizontalHeaderLabels(
            [
                "Cédula / ID",
                "Nombre Completo",
                "Condición",
                "Activo",
            ]
        )
        self.tabla.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.Stretch
        )
        self.tabla.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tabla.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.tabla.itemSelectionChanged.connect(self._on_fila_seleccionada)
        layout_principal.addWidget(self.tabla)

        # 2. Formulario de Edición
        grupo_edicion = QGroupBox("Datos del Empleado Seleccionado")
        form_layout = QFormLayout(grupo_edicion)

        self.txt_enno = QLineEdit()
        self.txt_enno.setReadOnly(True)
        form_layout.addRow("Cédula / ID:", self.txt_enno)

        self.txt_nombre = QLineEdit()
        form_layout.addRow("Nombre Completo (*):", self.txt_nombre)

        self.combo_condicion = QComboBox()
        self.combo_condicion.addItem("Fijo", CondicionEmpleado.FIJO)
        self.combo_condicion.addItem("Eventual", CondicionEmpleado.EVENTUAL)
        form_layout.addRow("Condición Laboral:", self.combo_condicion)

        self.combo_estado = QComboBox()
        self.combo_estado.addItem("Activo", True)
        self.combo_estado.addItem("Inactivo", False)
        form_layout.addRow("Estado:", self.combo_estado)

        self.chk_activo = QCheckBox("Empleado activo en nómina")
        self.chk_activo.setChecked(True)
        self.chk_activo.setVisible(False)
        self.combo_estado.currentIndexChanged.connect(
            lambda idx: self.chk_activo.setChecked(idx == 0)
        )

        layout_principal.addWidget(grupo_edicion)

        # 3. Botones de Acción
        layout_botones = QHBoxLayout()
        self.btn_guardar = QPushButton("Guardar Cambios")
        self.btn_guardar.setEnabled(False)
        self.btn_guardar.clicked.connect(self._on_guardar)

        self.btn_cerrar = QPushButton("Cerrar")
        self.btn_cerrar.setObjectName("btn_secundario")
        self.btn_cerrar.clicked.connect(self.accept)

        layout_botones.addStretch()
        layout_botones.addWidget(self.btn_guardar)
        layout_botones.addWidget(self.btn_cerrar)
        layout_principal.addLayout(layout_botones)

    def _cargar_empleados(self) -> None:
        self.empleados = self.repo.listar_todos()
        self.tabla.setRowCount(len(self.empleados))

        for idx, emp in enumerate(self.empleados):
            it_enno = QTableWidgetItem(str(emp.en_no))
            it_enno.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            it_nombre = QTableWidgetItem(emp.nombre_completo)
            it_cond = QTableWidgetItem(emp.condicion.value)
            it_cond.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            it_activo = QTableWidgetItem("Sí" if emp.activo else "No")
            it_activo.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            self.tabla.setItem(idx, 0, it_enno)
            self.tabla.setItem(idx, 1, it_nombre)
            self.tabla.setItem(idx, 2, it_cond)
            self.tabla.setItem(idx, 3, it_activo)

    def _on_fila_seleccionada(self) -> None:
        filas = self.tabla.selectedItems()
        if not filas:
            self.empleado_seleccionado = None
            self.btn_guardar.setEnabled(False)
            return

        row = self.tabla.currentRow()
        if 0 <= row < len(self.empleados):
            self.empleado_seleccionado = self.empleados[row]
            emp = self.empleado_seleccionado
            self.txt_enno.setText(str(emp.en_no))
            self.txt_nombre.setText(emp.nombre_completo)

            idx_cond = 0 if emp.condicion == CondicionEmpleado.FIJO else 1
            self.combo_condicion.setCurrentIndex(idx_cond)
            self.combo_estado.setCurrentIndex(0 if emp.activo else 1)
            self.chk_activo.setChecked(emp.activo)
            self.btn_guardar.setEnabled(True)

    def _on_guardar(self) -> None:
        if not self.empleado_seleccionado or self.empleado_seleccionado.id is None:
            return

        nombre = self.txt_nombre.text().strip()
        if not nombre:
            QMessageBox.warning(
                self,
                "Validación",
                "El nombre completo del empleado no puede estar vacío.",
            )
            return

        condicion = self.combo_condicion.currentData()
        activo = self.combo_estado.currentIndex() == 0
        fila_anterior = self.tabla.currentRow()

        try:
            self.repo.actualizar(
                empleado_id=self.empleado_seleccionado.id,
                nombre_completo=nombre,
                cedula=str(self.empleado_seleccionado.en_no),
                condicion=condicion,
                activo=activo,
            )
            QMessageBox.information(
                self, "Éxito", "Datos del empleado actualizados correctamente."
            )
            self._cargar_empleados()
            if 0 <= fila_anterior < self.tabla.rowCount():
                self.tabla.selectRow(fila_anterior)
        except (sqlite3.Error, ValueError, AttributeError, TypeError) as e:
            QMessageBox.critical(
                self, "Error", f"No se pudo actualizar el empleado: {e}"
            )
