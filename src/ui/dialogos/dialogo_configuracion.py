"""Diálogo modal para la parametrización de jornadas laborales y feriados (RF-8, RF-10)."""

import sqlite3
from datetime import date
from decimal import Decimal

from PySide6.QtCore import QDate, Qt, QTime
from PySide6.QtWidgets import (
    QDateEdit,
    QDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTimeEdit,
    QVBoxLayout,
    QWidget,
)

from src.core.models import ParametrosJornada
from src.db.repositorio_config import RepositorioConfiguracion
from src.ui.estilos import ESTILO_GLOBAL_QSS


class DialogoConfiguracion(QDialog):
    """Permite ajustar las tolerancias, horarios y días feriados de la empresa."""

    def __init__(
        self, conexion: sqlite3.Connection, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.conn = conexion
        self.repo = RepositorioConfiguracion(conexion)
        self._umbral_almuerzo_horas: Decimal = Decimal("5.0")

        self.setWindowTitle("Configuración de Jornada y Feriados — S500-Attendant")
        self.resize(700, 600)
        self.setStyleSheet(ESTILO_GLOBAL_QSS)

        self._construir_ui()
        self._cargar_datos()

    def _construir_ui(self) -> None:
        layout_principal = QVBoxLayout(self)
        layout_principal.setSpacing(14)

        # 1. Parámetros de Horarios y Tolerancias
        grupo_horarios = QGroupBox("Horarios Oficiales y Tolerancias (Lu-Vi)")
        form_layout = QFormLayout(grupo_horarios)

        self.time_entrada = QTimeEdit()
        self.time_entrada.setDisplayFormat("HH:mm")
        form_layout.addRow("Hora oficial de entrada:", self.time_entrada)

        self.spin_tol_entrada = QSpinBox()
        self.spin_tol_entrada.setRange(0, 60)
        self.spin_tol_entrada.setSuffix(" min")
        form_layout.addRow("Tolerancia para retardo:", self.spin_tol_entrada)

        self.time_salida_lj = QTimeEdit()
        self.time_salida_lj.setDisplayFormat("HH:mm")
        form_layout.addRow("Hora salida Lunes a Jueves:", self.time_salida_lj)

        self.time_salida_vi = QTimeEdit()
        self.time_salida_vi.setDisplayFormat("HH:mm")
        form_layout.addRow("Hora salida Viernes:", self.time_salida_vi)

        self.spin_tol_salida = QSpinBox()
        self.spin_tol_salida.setRange(0, 60)
        self.spin_tol_salida.setSuffix(" min")
        form_layout.addRow("Tolerancia salida anticipada:", self.spin_tol_salida)

        self.spin_desc_almuerzo = QSpinBox()
        self.spin_desc_almuerzo.setRange(0, 120)
        self.spin_desc_almuerzo.setSuffix(" min")
        form_layout.addRow("Descuento por almuerzo:", self.spin_desc_almuerzo)

        layout_principal.addWidget(grupo_horarios)

        # 2. Catálogo de Feriados
        grupo_feriados = QGroupBox("Catálogo de Feriados y Asuetos Oficiales")
        layout_fer = QVBoxLayout(grupo_feriados)

        self.tabla_feriados = QTableWidget()
        self.tabla_feriados.setColumnCount(2)
        self.tabla_feriados.setHorizontalHeaderLabels(["Fecha", "Descripción"])
        self.tabla_feriados.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.Stretch
        )
        self.tabla_feriados.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self.tabla_feriados.setSelectionMode(
            QTableWidget.SelectionMode.ExtendedSelection
        )
        layout_fer.addWidget(self.tabla_feriados)

        layout_nuevo_feriado = QHBoxLayout()

        lbl_desde = QLabel("Desde:")
        self.date_feriado = QDateEdit()
        self.date_feriado.setCalendarPopup(True)
        self.date_feriado.setDate(QDate.currentDate())
        self.date_feriado.dateChanged.connect(self._on_fecha_desde_cambiada)

        lbl_hasta = QLabel("Hasta:")
        self.date_feriado_hasta = QDateEdit()
        self.date_feriado_hasta.setCalendarPopup(True)
        self.date_feriado_hasta.setDate(QDate.currentDate())

        self.txt_desc_feriado = QLineEdit()
        self.txt_desc_feriado.setPlaceholderText("Descripción del feriado o asueto...")

        self.btn_agregar_feriado = QPushButton("Agregar Feriado(s)")
        self.btn_agregar_feriado.setObjectName("btn_secundario")
        self.btn_agregar_feriado.clicked.connect(self._on_agregar_feriado)

        self.btn_eliminar_feriado = QPushButton("Eliminar Seleccionado(s)")
        self.btn_eliminar_feriado.setObjectName("btn_revertir")
        self.btn_eliminar_feriado.clicked.connect(self._on_eliminar_feriado)

        layout_nuevo_feriado.addWidget(lbl_desde)
        layout_nuevo_feriado.addWidget(self.date_feriado)
        layout_nuevo_feriado.addWidget(lbl_hasta)
        layout_nuevo_feriado.addWidget(self.date_feriado_hasta)
        layout_nuevo_feriado.addWidget(self.txt_desc_feriado)
        layout_nuevo_feriado.addWidget(self.btn_agregar_feriado)
        layout_nuevo_feriado.addWidget(self.btn_eliminar_feriado)

        layout_fer.addLayout(layout_nuevo_feriado)
        layout_principal.addWidget(grupo_feriados)

        # 3. Acciones de Cierre
        layout_acciones = QHBoxLayout()
        self.btn_guardar = QPushButton("Guardar Configuración")
        self.btn_guardar.clicked.connect(self._on_guardar)

        self.btn_cerrar = QPushButton("Cerrar")
        self.btn_cerrar.setObjectName("btn_secundario")
        self.btn_cerrar.clicked.connect(self.accept)

        layout_acciones.addStretch()
        layout_acciones.addWidget(self.btn_guardar)
        layout_acciones.addWidget(self.btn_cerrar)
        layout_principal.addLayout(layout_acciones)

    def _cargar_datos(self) -> None:
        params = self.repo.obtener_parametros()
        self.time_entrada.setTime(
            QTime(params.hora_entrada.hour, params.hora_entrada.minute)
        )
        self.spin_tol_entrada.setValue(params.tolerancia_entrada_min)
        self.time_salida_lj.setTime(
            QTime(
                params.hora_salida_lunes_jueves.hour,
                params.hora_salida_lunes_jueves.minute,
            )
        )
        self.time_salida_vi.setTime(
            QTime(
                params.hora_salida_viernes.hour,
                params.hora_salida_viernes.minute,
            )
        )
        self.spin_tol_salida.setValue(params.tolerancia_salida_min)
        self.spin_desc_almuerzo.setValue(params.descuento_almuerzo_min)
        self._umbral_almuerzo_horas = params.umbral_almuerzo_horas

        self._cargar_tabla_feriados()

    def _cargar_tabla_feriados(self) -> None:
        cursor = self.conn.cursor()
        cursor.execute("SELECT fecha, descripcion FROM feriados ORDER BY fecha ASC;")
        filas = cursor.fetchall()
        self.tabla_feriados.setRowCount(len(filas))
        for idx, f in enumerate(filas):
            it_fec = QTableWidgetItem(f["fecha"])
            it_fec.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            it_desc = QTableWidgetItem(f["descripcion"])
            self.tabla_feriados.setItem(idx, 0, it_fec)
            self.tabla_feriados.setItem(idx, 1, it_desc)

    def _on_fecha_desde_cambiada(self, nueva_fecha: QDate) -> None:
        """Si la fecha final es menor que la nueva fecha inicial, la sincroniza automáticamente."""
        if self.date_feriado_hasta.date() < nueva_fecha:
            self.date_feriado_hasta.setDate(nueva_fecha)

    def _on_agregar_feriado(self) -> None:
        qfec_desde = self.date_feriado.date()
        qfec_hasta = self.date_feriado_hasta.date()
        fec_desde = date(qfec_desde.year(), qfec_desde.month(), qfec_desde.day())
        fec_hasta = date(qfec_hasta.year(), qfec_hasta.month(), qfec_hasta.day())

        if fec_hasta < fec_desde:
            QMessageBox.warning(
                self,
                "Aviso",
                "La fecha 'Hasta' no puede ser anterior a la fecha 'Desde'.",
            )
            return

        desc = self.txt_desc_feriado.text().strip()
        if not desc:
            QMessageBox.warning(
                self, "Aviso", "Indique la descripción o motivo del feriado."
            )
            return

        self.repo.agregar_rango_feriados(fec_desde, fec_hasta, desc)
        self.txt_desc_feriado.clear()
        self._cargar_tabla_feriados()

    def _on_eliminar_feriado(self) -> None:
        filas_seleccionadas = self.tabla_feriados.selectionModel().selectedRows()
        if not filas_seleccionadas:
            QMessageBox.warning(
                self,
                "Aviso",
                "Seleccione uno o más feriados de la tabla para eliminar.",
            )
            return

        for index in filas_seleccionadas:
            row = index.row()
            item = self.tabla_feriados.item(row, 0)
            if item is None:
                continue
            fec_str = item.text()
            try:
                partes = [int(p) for p in fec_str.split("-")]
                fec = date(partes[0], partes[1], partes[2])
                self.repo.eliminar_feriado(fec)
            except (ValueError, IndexError):
                continue

        self._cargar_tabla_feriados()

    def _on_guardar(self) -> None:
        t_ent = self.time_entrada.time()
        t_sal_lj = self.time_salida_lj.time()
        t_sal_vi = self.time_salida_vi.time()

        nuevos_params = ParametrosJornada(
            hora_entrada=t_ent.toPython(),
            tolerancia_entrada_min=self.spin_tol_entrada.value(),
            hora_salida_lunes_jueves=t_sal_lj.toPython(),
            hora_salida_viernes=t_sal_vi.toPython(),
            tolerancia_salida_min=self.spin_tol_salida.value(),
            descuento_almuerzo_min=self.spin_desc_almuerzo.value(),
            umbral_almuerzo_horas=self._umbral_almuerzo_horas,
        )
        self.repo.guardar_parametros(nuevos_params)
        QMessageBox.information(
            self, "Éxito", "Parámetros de jornada actualizados correctamente."
        )
        self.accept()
