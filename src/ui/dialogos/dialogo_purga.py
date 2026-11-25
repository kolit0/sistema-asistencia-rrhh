"""Diálogo administrativo para el mantenimiento y purga controlada de registros."""

import sqlite3
from pathlib import Path

from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from src.db.repositorio_justificaciones import RepositorioJustificaciones
from src.db.repositorio_marcajes import RepositorioMarcajes
from src.services.servicio_importador import respaldar_base_datos
from src.ui.estilos import ESTILO_GLOBAL_QSS


class DialogoPurgaRegistros(QDialog):
    """Permite a administradores purgar marcajes o reiniciar datos de asistencia previa confirmación."""

    def __init__(
        self,
        conexion: sqlite3.Connection,
        ruta_db: Path | str | None,
        anio: int,
        mes: int,
        mes_nombre: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.conn = conexion
        self.ruta_db = ruta_db
        self.anio = anio
        self.mes = mes
        self.mes_nombre = mes_nombre

        self.repo_marcajes = RepositorioMarcajes(conexion)
        self.repo_justificaciones = RepositorioJustificaciones(conexion)

        self.setWindowTitle(
            "Mantenimiento y Purga de Registros — Acceso Administrativo"
        )
        self.setFixedWidth(560)
        self.setModal(True)
        self.setStyleSheet(ESTILO_GLOBAL_QSS)

        self._construir_ui()

    def _construir_ui(self) -> None:
        layout_principal = QVBoxLayout(self)
        layout_principal.setSpacing(14)

        # 1. Cartel de Advertencia de Seguridad
        lbl_alerta = QLabel(
            "<b>ZONA DE MANTENIMIENTO ADMINISTRATIVO</b><br>"
            "Esta operación permite depurar marcajes importados o reiniciar la asistencia.<br>"
            "<i>Por seguridad, el sistema generará automáticamente una copia de respaldo antes de borrar.</i>"
        )
        lbl_alerta.setStyleSheet(
            "background-color: #FEF2F2; color: #991B1B; border: 1px solid #F87171; "
            "border-radius: 6px; padding: 10px; font-size: 11px;"
        )
        lbl_alerta.setWordWrap(True)
        layout_principal.addWidget(lbl_alerta)

        # 2. Opciones de Alcance de Purga
        grupo_alcance = QGroupBox("Seleccione el Alcance del Borrado")
        layout_grupo = QVBoxLayout(grupo_alcance)
        layout_grupo.setSpacing(10)

        self.rb_periodo = QRadioButton(
            f"Borrar únicamente marcajes de {self.mes_nombre} {self.anio}"
        )
        self.rb_periodo.setChecked(True)
        lbl_desc_periodo = QLabel(
            "Elimina solo los registros crudos del escáner en este mes para permitir "
            "reimportar un archivo corregido. El catálogo de empleados se conserva intacto."
        )
        lbl_desc_periodo.setStyleSheet(
            "color: #64748B; font-size: 11px; margin-left: 20px;"
        )
        lbl_desc_periodo.setWordWrap(True)

        self.chk_incluir_justificaciones = QCheckBox(
            f"Eliminar también las justificaciones registradas en {self.mes_nombre} {self.anio}"
        )
        self.chk_incluir_justificaciones.setStyleSheet(
            "margin-left: 20px; font-size: 11px;"
        )

        self.rb_todos = QRadioButton("Reinicio total de asistencia (Todos los meses)")
        lbl_desc_todos = QLabel(
            "Elimina todos los marcajes crudos de todos los períodos y todas las justificaciones. "
            "El directorio de empleados permanece registrado."
        )
        lbl_desc_todos.setStyleSheet(
            "color: #64748B; font-size: 11px; margin-left: 20px;"
        )
        lbl_desc_todos.setWordWrap(True)

        self.grupo_radios = QButtonGroup(self)
        self.grupo_radios.addButton(self.rb_periodo, 1)
        self.grupo_radios.addButton(self.rb_todos, 2)

        self.rb_periodo.toggled.connect(
            lambda checked: self.chk_incluir_justificaciones.setEnabled(checked)
        )

        layout_grupo.addWidget(self.rb_periodo)
        layout_grupo.addWidget(lbl_desc_periodo)
        layout_grupo.addWidget(self.chk_incluir_justificaciones)
        layout_grupo.addSpacing(6)
        layout_grupo.addWidget(self.rb_todos)
        layout_grupo.addWidget(lbl_desc_todos)
        layout_principal.addWidget(grupo_alcance)

        # 3. Confirmación Escrita Estricta
        lbl_instruccion = QLabel(
            "Para confirmar la eliminación, escriba la palabra <b>BORRAR</b>:"
        )
        layout_principal.addWidget(lbl_instruccion)

        self.txt_confirmacion = QLineEdit()
        self.txt_confirmacion.setPlaceholderText("Escriba BORRAR aquí")
        self.txt_confirmacion.textChanged.connect(self._on_texto_confirmacion_cambiado)
        layout_principal.addWidget(self.txt_confirmacion)

        # 4. Botones de Acción
        layout_botones = QHBoxLayout()
        layout_botones.addStretch()

        self.btn_cancelar = QPushButton("Cancelar")
        self.btn_cancelar.setObjectName("btn_secundario")
        self.btn_cancelar.clicked.connect(self.reject)

        self.btn_ejecutar = QPushButton("Ejecutar Purga de Registros")
        self.btn_ejecutar.setEnabled(False)
        self.btn_ejecutar.setStyleSheet(
            "QPushButton { background-color: #DC2626; color: white; font-weight: bold; padding: 6px 14px; border-radius: 4px; }"
            "QPushButton:hover { background-color: #B91C1C; }"
            "QPushButton:disabled { background-color: #FCA5A5; color: #FFFFFF; }"
        )
        self.btn_ejecutar.clicked.connect(self._on_ejecutar_purga)

        layout_botones.addWidget(self.btn_cancelar)
        layout_botones.addWidget(self.btn_ejecutar)
        layout_principal.addLayout(layout_botones)

    def _on_texto_confirmacion_cambiado(self, texto: str) -> None:
        es_valido = texto.strip() == "BORRAR"
        self.btn_ejecutar.setEnabled(es_valido)

    def _on_ejecutar_purga(self) -> None:
        if self.txt_confirmacion.text().strip() != "BORRAR":
            return

        # 1. Respaldo previo obligatorio
        backup_generado: Path | None = None
        if self.ruta_db:
            try:
                backup_generado = respaldar_base_datos(self.ruta_db)
            except OSError as e:
                QMessageBox.critical(
                    self,
                    "Error de Seguridad",
                    f"No se pudo crear el respaldo de seguridad previo:\n{e}\n"
                    "Por precaución, la purga ha sido cancelada.",
                )
                return

        # 2. Ejecutar la eliminación según la opción seleccionada
        try:
            if self.rb_periodo.isChecked():
                marcajes_borrados = self.repo_marcajes.eliminar_por_mes(
                    self.anio, self.mes
                )
                just_borradas = 0
                if self.chk_incluir_justificaciones.isChecked():
                    just_borradas = self.repo_justificaciones.eliminar_por_mes(
                        self.anio, self.mes
                    )

                msg = (
                    f"Purga del período {self.mes_nombre} {self.anio} completada con éxito:\n\n"
                    f"• Marcajes crudos eliminados: {marcajes_borrados}\n"
                    f"• Justificaciones eliminadas: {just_borradas}\n"
                )
            else:
                marcajes_borrados = self.repo_marcajes.eliminar_todos()
                just_borradas = self.repo_justificaciones.eliminar_todas()
                msg = (
                    "Reinicio total de asistencia completado con éxito:\n\n"
                    f"• Marcajes crudos eliminados: {marcajes_borrados}\n"
                    f"• Justificaciones eliminadas: {just_borradas}\n"
                )

            if backup_generado:
                msg += f"\nRespaldo de seguridad creado en:\n{backup_generado.name}"

            QMessageBox.information(self, "Operación Exitosa", msg)
            self.accept()
        except sqlite3.Error as e:
            QMessageBox.critical(
                self,
                "Error en Base de Datos",
                f"Ocurrió un error al purgar los registros:\n{e}",
            )
