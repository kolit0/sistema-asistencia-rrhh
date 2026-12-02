"""Ventana principal de la aplicación PySide6 (RF-11)."""

import sqlite3
from datetime import date, datetime
from pathlib import Path

from PySide6.QtCore import QModelIndex, Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QSplitter,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from src.db.connection import obtener_conexion
from src.db.migraciones import inicializar_base_datos
from src.db.repositorio_justificaciones import RepositorioJustificaciones
from src.services.servicio_asistencia import cargar_matriz_mensual
from src.services.servicio_exportador_excel import exportar_reporte_excel
from src.services.servicio_importador import (
    importar_archivo_agl,
    importar_archivo_info,
    respaldar_base_datos,
)
from src.ui.dialogos.dialogo_configuracion import DialogoConfiguracion
from src.ui.dialogos.dialogo_directorio import DialogoDirectorio
from src.ui.dialogos.dialogo_justificacion import DialogoJustificacion
from src.ui.dialogos.dialogo_purga import DialogoPurgaRegistros
from src.ui.estilos import ESTILO_GLOBAL_QSS
from src.ui.modelos_tabla import (
    CeldaDiaDTO,
    FilaEmpleadoDTO,
    MatrizMensualTableModel,
)
from src.ui.panel_detalle import PanelDetalleJornada


class VentanaPrincipal(QMainWindow):
    """Ventana principal corporativa con arquitectura Maestro-Detalle y diálogo modal de justificación."""

    def __init__(
        self,
        conexion: sqlite3.Connection | None = None,
        ruta_db: Path | str | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(
            "Sistema de Control de Asistencia e Incidencias Biométricas (S500-Attendant)"
        )
        self.resize(1280, 760)
        self.setStyleSheet(ESTILO_GLOBAL_QSS)

        self.ruta_db = Path(ruta_db).resolve() if ruta_db else None
        if conexion is None:
            self.conn = obtener_conexion(":memory:")
            inicializar_base_datos(self.conn)
        else:
            self.conn = conexion

        self.modelo_tabla: MatrizMensualTableModel | None = None
        self._construir_ui()
        self._conectar_eventos()
        self.recargar_datos_periodo()

    def _construir_ui(self) -> None:
        widget_central = QWidget(self)
        layout_central = QVBoxLayout(widget_central)
        layout_central.setContentsMargins(12, 12, 12, 12)
        layout_central.setSpacing(10)

        # 1. Barra de Herramientas y Acciones Superiores
        layout_acciones = QHBoxLayout()
        layout_acciones.setSpacing(8)

        # Selector de Período (Mes / Año)
        self.combo_mes = QComboBox()
        meses = [
            "Enero",
            "Febrero",
            "Marzo",
            "Abril",
            "Mayo",
            "Junio",
            "Julio",
            "Agosto",
            "Septiembre",
            "Octubre",
            "Noviembre",
            "Diciembre",
        ]
        self.combo_mes.addItems(meses)
        mes_actual = datetime.now().month - 1
        self.combo_mes.setCurrentIndex(mes_actual if 0 <= mes_actual <= 11 else 9)

        self.spin_anio = QSpinBox()
        self.spin_anio.setRange(2020, 2035)
        self.spin_anio.setValue(datetime.now().year)

        layout_acciones.addWidget(self.combo_mes)
        layout_acciones.addWidget(self.spin_anio)
        layout_acciones.addSpacing(16)

        # Botones Principales
        self.btn_importar_agl = QPushButton("Importar AGL_001.TXT")
        self.btn_importar_agl.setObjectName("btn_secundario")
        layout_acciones.addWidget(self.btn_importar_agl)

        self.btn_importar_info = QPushButton("Importar INFO.XLS")
        self.btn_importar_info.setObjectName("btn_secundario")
        layout_acciones.addWidget(self.btn_importar_info)

        self.btn_directorio = QPushButton("Directorio Personal")
        self.btn_directorio.setObjectName("btn_secundario")
        layout_acciones.addWidget(self.btn_directorio)

        self.btn_ajustes = QPushButton("Ajustes")
        self.btn_ajustes.setObjectName("btn_secundario")
        layout_acciones.addWidget(self.btn_ajustes)

        layout_acciones.addStretch()

        self.btn_exportar_excel = QPushButton("Exportar Excel (XLSX)")
        layout_acciones.addWidget(self.btn_exportar_excel)

        layout_central.addLayout(layout_acciones)

        # 2. Splitter Vertical Maestro-Detalle
        self.splitter = QSplitter(Qt.Orientation.Vertical)

        # Panel Superior: QTableView de la Matriz Mensual
        self.tabla_matriz = QTableView()
        self.tabla_matriz.setAlternatingRowColors(False)
        self.tabla_matriz.setSelectionBehavior(QTableView.SelectionBehavior.SelectItems)
        self.tabla_matriz.setSelectionMode(QTableView.SelectionMode.SingleSelection)
        self.tabla_matriz.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Interactive
        )
        self.tabla_matriz.verticalHeader().setDefaultSectionSize(26)
        self.tabla_matriz.clicked.connect(self.on_tabla_clic)
        self.tabla_matriz.doubleClicked.connect(self.on_tabla_doble_clic)

        self.splitter.addWidget(self.tabla_matriz)

        # Panel Inferior: Ficha de Detalle de Jornada
        self.panel_detalle = PanelDetalleJornada()
        self.panel_detalle.solicitar_justificacion.connect(
            self.on_solicitar_justificacion_detalle
        )
        self.panel_detalle.solicitar_reversion.connect(
            self.on_solicitar_reversion_detalle
        )

        self.splitter.addWidget(self.panel_detalle)
        self.splitter.setStretchFactor(0, 7)
        self.splitter.setStretchFactor(1, 3)

        layout_central.addWidget(self.splitter)
        self.setCentralWidget(widget_central)

    def _conectar_eventos(self) -> None:
        """Conecta las señales de los controles de usuario a sus manejadores."""
        self.combo_mes.currentIndexChanged.connect(self.recargar_datos_periodo)
        self.spin_anio.valueChanged.connect(self.recargar_datos_periodo)
        self.btn_importar_agl.clicked.connect(self.on_importar_agl)
        self.btn_importar_info.clicked.connect(self.on_importar_info)
        self.btn_directorio.clicked.connect(self.on_abrir_directorio)
        self.btn_ajustes.clicked.connect(self.on_abrir_ajustes)
        self.btn_exportar_excel.clicked.connect(self.on_exportar_excel)

        # Atajos administrativos de mantenimiento (Combinación compleja oculta)
        self.shortcut_purga_bs = QShortcut(
            QKeySequence("Ctrl+Alt+Shift+Backspace"), self
        )
        self.shortcut_purga_bs.activated.connect(self.on_abrir_purga)

        self.shortcut_purga_d = QShortcut(QKeySequence("Ctrl+Alt+Shift+D"), self)
        self.shortcut_purga_d.activated.connect(self.on_abrir_purga)

    def recargar_datos_periodo(self) -> None:
        """Consulta la base de datos para el mes y año seleccionados y actualiza la matriz."""
        mes = self.combo_mes.currentIndex() + 1
        anio = self.spin_anio.value()
        try:
            dias_del_mes, filas = cargar_matriz_mensual(anio, mes, self.conn)
            self.cargar_datos(dias_del_mes, filas, anio=anio, mes=mes)
        except (sqlite3.Error, ValueError, OSError) as e:
            QMessageBox.critical(
                self,
                "Error al Cargar Datos",
                f"No se pudo cargar la matriz del período: {e}",
            )

    def cargar_datos(
        self,
        dias_del_mes: int,
        filas: list[FilaEmpleadoDTO],
        anio: int = 2026,
        mes: int = 10,
    ) -> None:
        """Asigna el modelo de datos tabular a la vista."""
        self.modelo_tabla = MatrizMensualTableModel(
            dias_del_mes=dias_del_mes, filas=filas, anio=anio, mes=mes
        )
        self.tabla_matriz.setModel(self.modelo_tabla)
        self.panel_detalle.limpiar()

        # Ajuste de anchos iniciales
        header = self.tabla_matriz.horizontalHeader()
        header.resizeSection(0, 40)  # N°
        header.resizeSection(1, 95)  # Cédula / ID
        header.resizeSection(2, 200)  # Empleado

        for d in range(dias_del_mes):
            header.resizeSection(3 + d, 44)  # Días

        anchos_resumen = [88, 92, 72, 82, 82, 130, 126]
        for r, ancho in enumerate(anchos_resumen):
            header.resizeSection(3 + dias_del_mes + r, ancho)  # Resumen

    def on_tabla_clic(self, index: QModelIndex) -> None:
        """Al hacer clic en una celda, actualiza el panel inferior de detalle."""
        if not self.modelo_tabla or not index.isValid():
            return

        celda = self.modelo_tabla.obtener_celda_dto(index.row(), index.column())
        self.panel_detalle.mostrar_celda(celda)

    def on_tabla_doble_clic(self, index: QModelIndex) -> None:
        """Un doble clic en una fila o celda con incidencia abre el QDialog de justificación."""
        if not self.modelo_tabla or not index.isValid():
            return

        row = index.row()
        col = index.column()

        # 1. Si el doble clic fue en una celda de día
        celda = self.modelo_tabla.obtener_celda_dto(row, col)

        # 2. Si el doble clic fue en las columnas de empleado (0-2), buscar la primera incidencia de la fila
        if celda is None and col < 3:
            fila = self.modelo_tabla.obtener_fila_dto(row)
            if fila:
                for c in fila.dias.values():
                    if c.es_incidencia:
                        celda = c
                        break
                if celda is None and fila.dias:
                    celda = next(iter(fila.dias.values()))

        if celda is not None and (
            celda.es_incidencia
            or celda.jornada.estado_auditoria is not None
            or celda.fecha >= date.today()
        ):
            self.abrir_dialogo_justificacion(row, celda)

    def abrir_dialogo_justificacion(self, row: int, celda: CeldaDiaDTO) -> None:
        """Abre el diálogo modal de justificación y actualiza el modelo y la BD si se aprueba."""
        if not self.modelo_tabla:
            return

        dialogo = DialogoJustificacion(celda_dto=celda, parent=self)
        resultado = dialogo.exec()

        if resultado == 1:
            repo_just = RepositorioJustificaciones(self.conn)
            if dialogo.fue_revertido:
                repo_just.eliminar(celda.empleado_id, celda.fecha)
                self.modelo_tabla.limpiar_justificacion_celda(row, celda.dia)
            else:
                estado, motivo = dialogo.obtener_resultado()
                try:
                    repo_just.guardar_o_actualizar(
                        empleado_id=celda.empleado_id,
                        fecha=celda.fecha,
                        estado=estado,
                        motivo=motivo,
                    )
                except sqlite3.IntegrityError:
                    # En pruebas o datos aislados en memoria, asegurar existencia del empleado
                    from src.db.repositorio_empleados import RepositorioEmpleados

                    repo_emp = RepositorioEmpleados(self.conn)
                    repo_emp.obtener_o_crear(
                        en_no=celda.empleado_id,
                        nombre_por_defecto=celda.empleado_nombre,
                    )
                    repo_just.guardar_o_actualizar(
                        empleado_id=celda.empleado_id,
                        fecha=celda.fecha,
                        estado=estado,
                        motivo=motivo,
                    )

                self.modelo_tabla.actualizar_justificacion_celda(
                    row, celda.dia, estado, motivo
                )

            # Refrescar panel de detalle con los nuevos datos
            celda_actualizada = self.modelo_tabla.obtener_celda_dto(row, celda.dia + 2)
            self.panel_detalle.mostrar_celda(celda_actualizada)

    def on_solicitar_justificacion_detalle(self) -> None:
        """Acción del botón [Justificar / Auditar Incidencia] del panel de detalle."""
        if not self.modelo_tabla or not self.panel_detalle.celda_actual:
            return

        celda = self.panel_detalle.celda_actual
        for row_idx, fila in enumerate(self.modelo_tabla.filas):
            if fila.empleado.id == celda.empleado_id:
                self.abrir_dialogo_justificacion(row_idx, celda)
                break

    def on_solicitar_reversion_detalle(self) -> None:
        """Acción del botón [Limpiar / Revertir] del panel de detalle."""
        if not self.modelo_tabla or not self.panel_detalle.celda_actual:
            return

        celda = self.panel_detalle.celda_actual
        repo_just = RepositorioJustificaciones(self.conn)
        repo_just.eliminar(celda.empleado_id, celda.fecha)

        for row_idx, fila in enumerate(self.modelo_tabla.filas):
            if fila.empleado.id == celda.empleado_id:
                self.modelo_tabla.limpiar_justificacion_celda(row_idx, celda.dia)
                celda_act = self.modelo_tabla.obtener_celda_dto(row_idx, celda.dia + 2)
                self.panel_detalle.mostrar_celda(celda_act)
                break

    def on_importar_agl(self) -> None:
        """Manejador del botón Importar AGL_001.TXT."""
        ruta_archivo, _ = QFileDialog.getOpenFileName(
            self,
            "Seleccionar archivo de marcajes biométricos AGL",
            "",
            "Archivos de texto (*.txt *.TXT);;Todos los archivos (*.*)",
        )
        if not ruta_archivo:
            return

        try:
            if self.ruta_db:
                respaldar_base_datos(self.ruta_db)

            total_leidos, nuevos, creados = importar_archivo_agl(
                ruta_archivo, self.conn
            )
            QMessageBox.information(
                self,
                "Importación Exitosa",
                f"Procesamiento biométrico completado con éxito:\n\n"
                f"• Líneas leídas: {total_leidos}\n"
                f"• Nuevos marcajes insertados: {nuevos}\n"
                f"• Nuevos empleados enrolados: {creados}",
            )
            self.recargar_datos_periodo()
        except (sqlite3.Error, ValueError, OSError) as e:
            QMessageBox.critical(
                self,
                "Error en Importación",
                f"Ocurrió un error al importar el archivo AGL:\n{e}",
            )

    def on_importar_info(self) -> None:
        """Manejador del botón Importar INFO.XLS."""
        ruta_archivo, _ = QFileDialog.getOpenFileName(
            self,
            "Seleccionar archivo de personal INFO.XLS",
            "",
            "Archivos Excel (*.xls *.xlsx *.csv);;Todos los archivos (*.*)",
        )
        if not ruta_archivo:
            return

        try:
            if self.ruta_db:
                respaldar_base_datos(self.ruta_db)

            procesados, actualizados = importar_archivo_info(ruta_archivo, self.conn)
            QMessageBox.information(
                self,
                "Sincronización Exitosa",
                f"Directorio de personal actualizado con éxito:\n\n"
                f"• Empleados procesados: {procesados}\n"
                f"• Registros sincronizados: {actualizados}",
            )
            self.recargar_datos_periodo()
        except (sqlite3.Error, ValueError, OSError) as e:
            QMessageBox.critical(
                self,
                "Error en Sincronización",
                f"Ocurrió un error al sincronizar el personal:\n{e}",
            )

    def on_abrir_directorio(self) -> None:
        """Abre el diálogo modal de gestión de empleados."""
        dialogo = DialogoDirectorio(conexion=self.conn, parent=self)
        dialogo.exec()
        self.recargar_datos_periodo()

    def on_abrir_ajustes(self) -> None:
        """Abre el diálogo modal de parametrización de jornada y feriados."""
        dialogo = DialogoConfiguracion(conexion=self.conn, parent=self)
        dialogo.exec()
        self.recargar_datos_periodo()

    def on_abrir_purga(self) -> None:
        """Abre el diálogo administrativo de purga y reinicio de registros (atajo oculto)."""
        mes = self.combo_mes.currentIndex() + 1
        anio = self.spin_anio.value()
        mes_nombre = self.combo_mes.currentText()
        dialogo = DialogoPurgaRegistros(
            conexion=self.conn,
            ruta_db=self.ruta_db,
            anio=anio,
            mes=mes,
            mes_nombre=mes_nombre,
            parent=self,
        )
        if dialogo.exec() == 1:
            self.recargar_datos_periodo()

    def on_exportar_excel(self) -> None:
        """Genera y guarda el libro Excel (.xlsx) con Matriz y Detalle de Incidencias."""
        if not self.modelo_tabla or not self.modelo_tabla.filas:
            QMessageBox.warning(
                self,
                "Aviso",
                "No hay registros cargados para exportar en el período seleccionado.",
            )
            return

        mes = self.combo_mes.currentIndex() + 1
        anio = self.spin_anio.value()
        nombre_sugerido = f"Reporte_Asistencia_{anio}_{mes:02d}.xlsx"

        ruta_guardar, _ = QFileDialog.getSaveFileName(
            self,
            "Guardar Reporte de Asistencia en Excel",
            nombre_sugerido,
            "Libros de Excel (*.xlsx)",
        )
        if not ruta_guardar:
            return

        if not ruta_guardar.lower().endswith(".xlsx"):
            ruta_guardar += ".xlsx"

        try:
            empleados = [f.empleado for f in self.modelo_tabla.filas]
            jornadas_por_empleado = {
                f.empleado.id: [c.jornada for c in f.dias.values()]
                for f in self.modelo_tabla.filas
            }
            resumenes_por_empleado = {
                f.empleado.id: f.resumen for f in self.modelo_tabla.filas
            }

            exportar_reporte_excel(
                ruta_salida=ruta_guardar,
                mes=mes,
                anio=anio,
                empleados=empleados,
                jornadas_por_empleado=jornadas_por_empleado,
                resumenes_por_empleado=resumenes_por_empleado,
            )
            QMessageBox.information(
                self,
                "Exportación Exitosa",
                f"El reporte de asistencia ha sido generado exitosamente en:\n{ruta_guardar}",
            )
        except (OSError, ValueError, TypeError, sqlite3.Error) as e:
            QMessageBox.critical(
                self,
                "Error al Exportar",
                f"No se pudo guardar el archivo Excel:\n{e}",
            )
