"""Diálogo modal para la gestión y edición por lotes del Directorio de Personal (RF-9)."""

import sqlite3
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtGui import QCloseEvent, QColor, QFont
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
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
from src.ui.estilos import (
    COLOR_JUSTIFICADO_FONDO,
    COLOR_PRIMARIO,
    COLOR_TEXTO_MUTED,
    ESTILO_GLOBAL_QSS,
)


class DialogoDirectorio(QDialog):
    """Permite auditar y actualizar múltiples empleados en un solo lote antes de guardar."""

    def __init__(
        self, conexion: sqlite3.Connection, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.conn = conexion
        self.repo = RepositorioEmpleados(conexion)
        self.empleados: list[Empleado] = []
        self.empleado_seleccionado: Empleado | None = None
        self._borradores: dict[int, dict[str, Any]] = {}
        self._sincronizando = False
        self._cierre_confirmado = False

        self.setWindowTitle("Directorio de Personal — Asia-Teco S500CD")
        self.resize(820, 580)
        self.setStyleSheet(ESTILO_GLOBAL_QSS)

        self._construir_ui()
        self._cargar_empleados()

    def _construir_ui(self) -> None:
        layout_principal = QVBoxLayout(self)
        layout_principal.setSpacing(12)

        # 0. Barra superior de búsqueda rápida e instrucción
        layout_busqueda = QHBoxLayout()
        lbl_buscar = QLabel("Buscar:")
        self.txt_buscar = QLineEdit()
        self.txt_buscar.setPlaceholderText(
            "Filtrar por cédula / ID o nombre completo..."
        )
        self.txt_buscar.setClearButtonEnabled(True)
        self.txt_buscar.textChanged.connect(self._aplicar_filtro_tabla)

        lbl_ayuda = QLabel(
            "Puede modificar varios empleados en la tabla o en el formulario y guardar todo al final."
        )
        lbl_ayuda.setStyleSheet(f"color: {COLOR_TEXTO_MUTED}; font-size: 11px;")

        layout_busqueda.addWidget(lbl_buscar)
        layout_busqueda.addWidget(self.txt_buscar, stretch=1)
        layout_busqueda.addWidget(lbl_ayuda)
        layout_principal.addLayout(layout_busqueda)

        # 1. Tabla de Empleados con edición directa de Condición y Estado
        self.tabla = QTableWidget()
        self.tabla.setColumnCount(4)
        self.tabla.setHorizontalHeaderLabels(
            [
                "Cédula / ID",
                "Nombre Completo",
                "Condición",
                "Estado",
            ]
        )
        self.tabla.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.Stretch
        )
        self.tabla.setColumnWidth(0, 110)
        self.tabla.setColumnWidth(2, 125)
        self.tabla.setColumnWidth(3, 125)
        self.tabla.verticalHeader().setDefaultSectionSize(32)
        self.tabla.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tabla.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.tabla.itemSelectionChanged.connect(self._on_fila_seleccionada)
        self.tabla.itemChanged.connect(self._on_item_tabla_editado)
        layout_principal.addWidget(self.tabla)

        # 2. Formulario de Edición Sincronizado
        grupo_edicion = QGroupBox("Datos del Empleado Seleccionado")
        form_layout = QFormLayout(grupo_edicion)

        self.txt_enno = QLineEdit()
        self.txt_enno.setReadOnly(True)
        form_layout.addRow("Cédula / ID:", self.txt_enno)

        self.txt_nombre = QLineEdit()
        self.txt_nombre.textEdited.connect(self._on_formulario_editado)
        form_layout.addRow("Nombre Completo (*):", self.txt_nombre)

        self.combo_condicion = QComboBox()
        self.combo_condicion.addItem("Fijo", CondicionEmpleado.FIJO)
        self.combo_condicion.addItem("Eventual", CondicionEmpleado.EVENTUAL)
        self.combo_condicion.currentIndexChanged.connect(self._on_formulario_editado)
        form_layout.addRow("Condición Laboral:", self.combo_condicion)

        self.combo_estado = QComboBox()
        self.combo_estado.addItem("Activo", True)
        self.combo_estado.addItem("Inactivo", False)
        self.combo_estado.currentIndexChanged.connect(self._on_combo_estado_cambiado)
        form_layout.addRow("Estado:", self.combo_estado)

        self.chk_activo = QCheckBox("Empleado activo en nómina")
        self.chk_activo.setChecked(True)
        self.chk_activo.setVisible(False)

        layout_principal.addWidget(grupo_edicion)

        # 3. Barra de Estado de Cambios y Botones de Acción por Lotes
        layout_botones = QHBoxLayout()

        self.lbl_cambios_pendientes = QLabel("Sin cambios pendientes")
        self.lbl_cambios_pendientes.setStyleSheet(
            f"color: {COLOR_TEXTO_MUTED}; font-size: 12px;"
        )

        self.btn_descartar = QPushButton("Descartar Cambios")
        self.btn_descartar.setObjectName("btn_secundario")
        self.btn_descartar.setEnabled(False)
        self.btn_descartar.clicked.connect(self._on_descartar)

        self.btn_guardar = QPushButton("Guardar Cambios")
        self.btn_guardar.setEnabled(False)
        self.btn_guardar.clicked.connect(self._on_guardar)

        self.btn_cerrar = QPushButton("Cerrar")
        self.btn_cerrar.setObjectName("btn_secundario")
        self.btn_cerrar.clicked.connect(self._on_cerrar)

        layout_botones.addWidget(self.lbl_cambios_pendientes)
        layout_botones.addStretch()
        layout_botones.addWidget(self.btn_descartar)
        layout_botones.addWidget(self.btn_guardar)
        layout_botones.addWidget(self.btn_cerrar)
        layout_principal.addLayout(layout_botones)

    def _valores_actuales_empleado(self, emp: Empleado) -> dict[str, Any]:
        """Retorna los valores efectivos de un empleado (borrador si existe, o valor en BD)."""
        if emp.id is not None and emp.id in self._borradores:
            return self._borradores[emp.id]
        return {
            "nombre_completo": emp.nombre_completo,
            "condicion": emp.condicion,
            "activo": emp.activo,
        }

    def _registrar_borrador(
        self,
        row: int,
        nombre_completo: str,
        condicion: CondicionEmpleado,
        activo: bool,
    ) -> None:
        """Registra o limpia un cambio pendiente en memoria comparándolo contra el valor original."""
        if not (0 <= row < len(self.empleados)):
            return

        emp = self.empleados[row]
        if emp.id is None:
            return

        cambio_detectado = (
            nombre_completo.strip() != emp.nombre_completo.strip()
            or condicion != emp.condicion
            or activo != emp.activo
        )

        if cambio_detectado:
            self._borradores[emp.id] = {
                "nombre_completo": nombre_completo,
                "condicion": condicion,
                "activo": activo,
            }
        else:
            self._borradores.pop(emp.id, None)

        self._estilizar_fila(row, modificado=cambio_detectado)
        self._actualizar_estado_cambios()

    def _estilizar_fila(self, row: int, modificado: bool) -> None:
        """Aplica o limpia el resaltado visual de una fila con cambios pendientes."""
        fondo = QColor(COLOR_JUSTIFICADO_FONDO) if modificado else QColor("#FFFFFF")
        fuente = QFont()
        fuente.setBold(modificado)

        for col in (0, 1):
            item = self.tabla.item(row, col)
            if item is not None:
                item.setBackground(fondo)
                item.setFont(fuente)

    def _actualizar_estado_cambios(self) -> None:
        """Actualiza el indicador de cambios pendientes y el estado de los botones."""
        cantidad = len(self._borradores)
        if cantidad > 0:
            self.lbl_cambios_pendientes.setText(
                f"{cantidad} empleado(s) con cambios sin guardar"
            )
            self.lbl_cambios_pendientes.setStyleSheet(
                f"color: {COLOR_PRIMARIO}; font-weight: bold; font-size: 12px;"
            )
            self.btn_guardar.setText(f"Guardar Cambios ({cantidad})")
            self.btn_guardar.setEnabled(True)
            self.btn_descartar.setEnabled(True)
        else:
            self.lbl_cambios_pendientes.setText("Sin cambios pendientes")
            self.lbl_cambios_pendientes.setStyleSheet(
                f"color: {COLOR_TEXTO_MUTED}; font-size: 12px;"
            )
            self.btn_guardar.setText("Guardar Cambios")
            self.btn_guardar.setEnabled(self.empleado_seleccionado is not None)
            self.btn_descartar.setEnabled(False)

    def _cargar_empleados(self) -> None:
        """Carga el catálogo completo desde SQLite y construye las filas interactivas."""
        self._sincronizando = True
        try:
            self._borradores.clear()
            self.empleados = self.repo.listar_todos()
            self.tabla.setRowCount(len(self.empleados))

            for idx, emp in enumerate(self.empleados):
                it_enno = QTableWidgetItem(str(emp.en_no))
                it_enno.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                it_enno.setFlags(it_enno.flags() & ~Qt.ItemFlag.ItemIsEditable)

                it_nombre = QTableWidgetItem(emp.nombre_completo)

                self.tabla.setItem(idx, 0, it_enno)
                self.tabla.setItem(idx, 1, it_nombre)

                # Combo inline para Condición Laboral
                cmb_cond = QComboBox()
                cmb_cond.addItem("Fijo", CondicionEmpleado.FIJO)
                cmb_cond.addItem("Eventual", CondicionEmpleado.EVENTUAL)
                cmb_cond.setCurrentIndex(
                    0 if emp.condicion == CondicionEmpleado.FIJO else 1
                )
                cmb_cond.currentIndexChanged.connect(
                    lambda _idx, r=idx: self._on_combo_tabla_cambiado(r)
                )
                self.tabla.setCellWidget(idx, 2, cmb_cond)

                # Combo inline para Estado Activo / Inactivo
                cmb_est = QComboBox()
                cmb_est.addItem("Activo", True)
                cmb_est.addItem("Inactivo", False)
                cmb_est.setCurrentIndex(0 if emp.activo else 1)
                cmb_est.currentIndexChanged.connect(
                    lambda _idx, r=idx: self._on_combo_tabla_cambiado(r)
                )
                self.tabla.setCellWidget(idx, 3, cmb_est)

                self._estilizar_fila(idx, modificado=False)

            self._aplicar_filtro_tabla(self.txt_buscar.text())
        finally:
            self._sincronizando = False

        self._actualizar_estado_cambios()

    def _aplicar_filtro_tabla(self, texto: str) -> None:
        """Filtra visualmente las filas sin alterar ni perder cambios pendientes."""
        termino = texto.strip().lower()
        for row, emp in enumerate(self.empleados):
            datos = self._valores_actuales_empleado(emp)
            coincide = (
                not termino
                or termino in str(emp.en_no).lower()
                or termino in str(datos["nombre_completo"]).lower()
            )
            self.tabla.setRowHidden(row, not coincide)

    def _cargar_fila_en_formulario(self, row: int) -> None:
        """Sincroniza el formulario inferior con los valores actuales (o borrador) de la fila."""
        if not (0 <= row < len(self.empleados)):
            return

        self._sincronizando = True
        try:
            emp = self.empleados[row]
            datos = self._valores_actuales_empleado(emp)
            self.empleado_seleccionado = emp

            self.txt_enno.setText(str(emp.en_no))
            self.txt_nombre.setText(str(datos["nombre_completo"]))

            cond = datos["condicion"]
            idx_cond = 0 if cond == CondicionEmpleado.FIJO else 1
            self.combo_condicion.setCurrentIndex(idx_cond)

            activo = bool(datos["activo"])
            self.combo_estado.setCurrentIndex(0 if activo else 1)
            self.chk_activo.setChecked(activo)
        finally:
            self._sincronizando = False

        self._actualizar_estado_cambios()

    def _on_fila_seleccionada(self) -> None:
        filas = self.tabla.selectedItems()
        if not filas:
            self.empleado_seleccionado = None
            self._actualizar_estado_cambios()
            return

        row = self.tabla.currentRow()
        if 0 <= row < len(self.empleados):
            self._cargar_fila_en_formulario(row)

    def _on_combo_estado_cambiado(self, idx: int) -> None:
        self.chk_activo.setChecked(idx == 0)
        self._on_formulario_editado()

    def _on_formulario_editado(self) -> None:
        """Sincroniza cambios del formulario inferior hacia la fila y el mapa de borradores."""
        if self._sincronizando or self.empleado_seleccionado is None:
            return

        row = self.tabla.currentRow()
        if not (0 <= row < len(self.empleados)):
            return
        if self.empleados[row].id != self.empleado_seleccionado.id:
            return

        nombre = self.txt_nombre.text()
        condicion = self.combo_condicion.currentData()
        if not isinstance(condicion, CondicionEmpleado):
            condicion = (
                CondicionEmpleado.FIJO
                if self.combo_condicion.currentIndex() == 0
                else CondicionEmpleado.EVENTUAL
            )
        activo = self.combo_estado.currentIndex() == 0

        self._sincronizando = True
        try:
            it_nombre = self.tabla.item(row, 1)
            if it_nombre is not None:
                it_nombre.setText(nombre)

            cmb_cond = self.tabla.cellWidget(row, 2)
            if isinstance(cmb_cond, QComboBox):
                cmb_cond.setCurrentIndex(
                    0 if condicion == CondicionEmpleado.FIJO else 1
                )

            cmb_est = self.tabla.cellWidget(row, 3)
            if isinstance(cmb_est, QComboBox):
                cmb_est.setCurrentIndex(0 if activo else 1)
        finally:
            self._sincronizando = False

        self._registrar_borrador(row, nombre, condicion, activo)

    def _on_item_tabla_editado(self, item: QTableWidgetItem) -> None:
        """Sincroniza la edición directa del nombre en la celda de la tabla."""
        if self._sincronizando or item.column() != 1:
            return

        row = item.row()
        if not (0 <= row < len(self.empleados)):
            return

        emp = self.empleados[row]
        datos_previos = self._valores_actuales_empleado(emp)
        nuevo_nombre = item.text()

        self._registrar_borrador(
            row,
            nuevo_nombre,
            datos_previos["condicion"],
            bool(datos_previos["activo"]),
        )

        if self.tabla.currentRow() == row:
            self._sincronizando = True
            try:
                self.txt_nombre.setText(nuevo_nombre)
            finally:
                self._sincronizando = False

    def _on_combo_tabla_cambiado(self, row: int) -> None:
        """Sincroniza cambios hechos directamente en los desplegables de cualquier fila."""
        if self._sincronizando or not (0 <= row < len(self.empleados)):
            return

        emp = self.empleados[row]
        datos_previos = self._valores_actuales_empleado(emp)

        cmb_cond = self.tabla.cellWidget(row, 2)
        condicion = datos_previos["condicion"]
        if isinstance(cmb_cond, QComboBox):
            val_cond = cmb_cond.currentData()
            condicion = (
                val_cond
                if isinstance(val_cond, CondicionEmpleado)
                else (
                    CondicionEmpleado.FIJO
                    if cmb_cond.currentIndex() == 0
                    else CondicionEmpleado.EVENTUAL
                )
            )

        cmb_est = self.tabla.cellWidget(row, 3)
        activo = bool(datos_previos["activo"])
        if isinstance(cmb_est, QComboBox):
            activo = cmb_est.currentIndex() == 0

        self._registrar_borrador(
            row,
            str(datos_previos["nombre_completo"]),
            condicion,
            activo,
        )

        if self.tabla.currentRow() == row:
            self._sincronizando = True
            try:
                self.combo_condicion.setCurrentIndex(
                    0 if condicion == CondicionEmpleado.FIJO else 1
                )
                self.combo_estado.setCurrentIndex(0 if activo else 1)
                self.chk_activo.setChecked(activo)
            finally:
                self._sincronizando = False

    def _on_descartar(self) -> None:
        """Descarta todas las modificaciones sin guardar y recarga el estado de la BD."""
        if not self._borradores:
            return

        fila_anterior = self.tabla.currentRow()
        self._cargar_empleados()
        if 0 <= fila_anterior < self.tabla.rowCount():
            self.tabla.selectRow(fila_anterior)

    def _on_guardar(self) -> bool:
        """Persiste todos los cambios acumulados en una sola transacción SQLite."""
        # Asegurar captura de cualquier cambio en el formulario activo
        if not self._sincronizando and self.empleado_seleccionado is not None:
            self._on_formulario_editado()

        if not self._borradores:
            QMessageBox.information(
                self, "Sin cambios", "No hay cambios nuevos por guardar."
            )
            return True

        # Validar todos los borradores antes de escribir en la base de datos
        empleados_por_id = {
            emp.id: (idx, emp)
            for idx, emp in enumerate(self.empleados)
            if emp.id is not None
        }
        lote: list[tuple[int, str, str | None, CondicionEmpleado | str, bool]] = []

        for emp_id, datos in self._borradores.items():
            par = empleados_por_id.get(emp_id)
            if par is None:
                continue
            row_idx, emp = par
            nombre = str(datos["nombre_completo"]).strip()
            if not nombre:
                self.tabla.selectRow(row_idx)
                self.txt_nombre.setFocus()
                QMessageBox.warning(
                    self,
                    "Validación",
                    f"El nombre completo del empleado con Cédula/ID {emp.en_no} no puede estar vacío.",
                )
                return False

            lote.append(
                (
                    emp_id,
                    nombre,
                    str(emp.en_no),
                    datos["condicion"],
                    bool(datos["activo"]),
                )
            )

        fila_anterior = self.tabla.currentRow()
        try:
            total_actualizados = self.repo.actualizar_lote(lote)
            QMessageBox.information(
                self,
                "Éxito",
                f"Se actualizaron {total_actualizados} empleado(s) correctamente.",
            )
            self._cargar_empleados()
            if 0 <= fila_anterior < self.tabla.rowCount():
                self.tabla.selectRow(fila_anterior)
            return True
        except (sqlite3.Error, ValueError, AttributeError, TypeError) as e:
            QMessageBox.critical(
                self, "Error", f"No se pudieron guardar los cambios del personal: {e}"
            )
            return False

    def _confirmar_cierre_si_pendientes(self) -> bool:
        """Consulta al usuario si intenta cerrar con modificaciones sin guardar."""
        if not self._borradores:
            return True

        respuesta = QMessageBox.question(
            self,
            "Cambios sin guardar",
            f"Tiene {len(self._borradores)} empleado(s) con cambios sin guardar.\n"
            "¿Desea guardarlos antes de cerrar?",
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No
            | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Yes,
        )
        if respuesta == QMessageBox.StandardButton.Cancel:
            return False
        if respuesta == QMessageBox.StandardButton.Yes:
            return self._on_guardar()
        return True

    def _on_cerrar(self) -> None:
        if self._confirmar_cierre_si_pendientes():
            self._cierre_confirmado = True
            self.accept()

    def closeEvent(self, event: QCloseEvent) -> None:
        """Intercepta el cierre por botón 'X' o Escape si hay cambios sin guardar."""
        if self._cierre_confirmado or self._confirmar_cierre_si_pendientes():
            event.accept()
        else:
            event.ignore()
