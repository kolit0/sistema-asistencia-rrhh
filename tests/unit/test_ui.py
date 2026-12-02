"""Pruebas unitarias para la capa de interfaz gráfica y ViewModels (T5 / RF-5, RF-11)."""

import os
from datetime import date, time
from decimal import Decimal
from unittest.mock import patch

import pytest

# Configurar ejecución Qt en modo headless para entornos de prueba
os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PySide6.QtCore import QModelIndex, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication

from src.core.models import (
    Empleado,
    EstadoAuditoria,
    JornadaDiaria,
    ResumenMensualEmpleado,
    TipoIncidencia,
)
from src.ui.dialogos.dialogo_justificacion import DialogoJustificacion
from src.ui.estilos import (
    COLOR_INJUSTIFICADO_FONDO,
    COLOR_JUSTIFICADO_FONDO,
    COLOR_NO_LABORABLE_FONDO,
    COLOR_PENDIENTE_FONDO,
    COLOR_REGULAR_FONDO,
)
from src.ui.main_window import VentanaPrincipal
from src.ui.modelos_tabla import (
    FilaEmpleadoDTO,
    MatrizMensualTableModel,
    crear_celda_dto,
)


@pytest.fixture(scope="session")
def app_qt() -> QApplication:
    """Fixture que garantiza una instancia activa de QApplication."""
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def test_celda_dia_dto_formato_y_colores() -> None:
    """Verifica que cada tipo de jornada genere el texto, semántica y colores correctos."""
    emp = Empleado(id=1, en_no=101, nombre_completo="CARLOS PÉREZ", cedula="V-11223344")

    # 1. Día Regular asistido
    j_reg = JornadaDiaria(
        empleado_id=1,
        fecha=date(2026, 10, 1),
        entrada=time(8, 0),
        salida=time(17, 0),
        horas_netas=Decimal("8.00"),
        incidencia_detectada=TipoIncidencia.REGULAR,
    )
    c_reg = crear_celda_dto(emp, j_reg)
    assert c_reg.texto_mostrado == "08:00"
    assert c_reg.es_incidencia is False
    assert c_reg.color_fondo == COLOR_REGULAR_FONDO

    # 2. Retardo Pendiente (Ámbar)
    j_ret_pend = JornadaDiaria(
        empleado_id=1,
        fecha=date(2026, 10, 2),
        entrada=time(8, 25),
        salida=time(17, 0),
        horas_netas=Decimal("7.58"),
        incidencia_detectada=TipoIncidencia.RETARDO,
        estado_auditoria=EstadoAuditoria.PENDIENTE,
    )
    c_ret_pend = crear_celda_dto(emp, j_ret_pend)
    assert c_ret_pend.texto_mostrado == "07:35"
    assert c_ret_pend.es_incidencia is True
    assert c_ret_pend.color_fondo == COLOR_PENDIENTE_FONDO

    # 3. Retardo Justificado (Azul)
    j_ret_just = JornadaDiaria(
        empleado_id=1,
        fecha=date(2026, 10, 3),
        entrada=time(8, 25),
        salida=time(17, 0),
        horas_netas=Decimal("7.58"),
        incidencia_detectada=TipoIncidencia.RETARDO,
        estado_auditoria=EstadoAuditoria.JUSTIFICADO,
        motivo_justificacion="Cita médica",
    )
    c_ret_just = crear_celda_dto(emp, j_ret_just)
    assert c_ret_just.texto_mostrado == "07:35"
    assert c_ret_just.color_fondo == COLOR_JUSTIFICADO_FONDO

    # 4. Inasistencia Injustificada (Rojo) -> "F"
    j_falta = JornadaDiaria(
        empleado_id=1,
        fecha=date(2026, 10, 5),
        horas_netas=Decimal("0.00"),
        incidencia_detectada=TipoIncidencia.INASISTENCIA,
        estado_auditoria=EstadoAuditoria.INJUSTIFICADO,
    )
    c_falta = crear_celda_dto(emp, j_falta)
    assert c_falta.texto_mostrado == "F"
    assert c_falta.color_fondo == COLOR_INJUSTIFICADO_FONDO

    # 5. Inasistencia Justificada -> "FJ"
    j_falta_just = JornadaDiaria(
        empleado_id=1,
        fecha=date(2026, 10, 6),
        horas_netas=Decimal("0.00"),
        incidencia_detectada=TipoIncidencia.INASISTENCIA,
        estado_auditoria=EstadoAuditoria.JUSTIFICADO,
        motivo_justificacion="Reposo",
    )
    c_falta_just = crear_celda_dto(emp, j_falta_just)
    assert c_falta_just.texto_mostrado == "FJ"
    assert c_falta_just.color_fondo == COLOR_JUSTIFICADO_FONDO

    # 6. No Laborable (Gris) -> "-"
    j_nolab = JornadaDiaria(
        empleado_id=1,
        fecha=date(2026, 10, 11),  # Domingo
        incidencia_detectada=TipoIncidencia.NO_LABORABLE,
    )
    c_nolab = crear_celda_dto(emp, j_nolab)
    assert c_nolab.texto_mostrado == "-"
    assert c_nolab.es_incidencia is False
    assert c_nolab.color_fondo == COLOR_NO_LABORABLE_FONDO


def test_matriz_mensual_table_model(app_qt: QApplication) -> None:
    """Verifica que el TableModel de PySide6 exponga la matriz completa y roles de Qt."""
    emp = Empleado(id=1, en_no=101, nombre_completo="CARLOS PÉREZ", cedula="V-11223344")

    j1 = JornadaDiaria(
        empleado_id=1,
        fecha=date(2026, 10, 1),
        entrada=time(8, 0),
        salida=time(17, 0),
        horas_netas=Decimal("8.00"),
        incidencia_detectada=TipoIncidencia.REGULAR,
    )
    j2 = JornadaDiaria(
        empleado_id=1,
        fecha=date(2026, 10, 2),
        entrada=time(8, 30),
        salida=time(17, 0),
        horas_netas=Decimal("7.50"),
        incidencia_detectada=TipoIncidencia.RETARDO,
        estado_auditoria=EstadoAuditoria.PENDIENTE,
    )

    dias_dict = {
        1: crear_celda_dto(emp, j1),
        2: crear_celda_dto(emp, j2),
    }

    resumen = ResumenMensualEmpleado(
        empleado_id=1,
        total_horas_trabajadas=Decimal("15.50"),
        dias_asistidos=2,
        retardos_penalizables=1,
        total_horas_retraso=Decimal("0.33"),
        total_segundos_retraso=1200,
        total_horas_extras=Decimal("3.00"),
        total_segundos_extras=10800,
    )

    fila_dto = FilaEmpleadoDTO(
        empleado=emp,
        dias=dias_dict,
        resumen=resumen,
    )

    model = MatrizMensualTableModel(dias_del_mes=31, filas=[fila_dto])

    # 1 fila, 3 cols fijas + 31 días + 7 cols resumen = 41 columnas
    assert model.rowCount() == 1
    assert model.columnCount() == 41

    # Headers
    assert (
        model.headerData(0, Qt.Orientation.Horizontal, Qt.ItemDataRole.DisplayRole)
        == "N°"
    )
    assert (
        model.headerData(1, Qt.Orientation.Horizontal, Qt.ItemDataRole.DisplayRole)
        == "Cédula / ID"
    )
    assert (
        model.headerData(2, Qt.Orientation.Horizontal, Qt.ItemDataRole.DisplayRole)
        == "Empleado"
    )
    assert (
        model.headerData(3, Qt.Orientation.Horizontal, Qt.ItemDataRole.DisplayRole)
        == "J 01"
    )
    assert (
        model.headerData(33, Qt.Orientation.Horizontal, Qt.ItemDataRole.DisplayRole)
        == "S 31"
    )
    assert (
        model.headerData(34, Qt.Orientation.Horizontal, Qt.ItemDataRole.DisplayRole)
        == "Total Horas"
    )
    assert (
        model.headerData(36, Qt.Orientation.Horizontal, Qt.ItemDataRole.DisplayRole)
        == "Retardos"
    )
    assert (
        model.headerData(39, Qt.Orientation.Horizontal, Qt.ItemDataRole.DisplayRole)
        == "Total Horas Retraso"
    )
    assert (
        model.headerData(40, Qt.Orientation.Horizontal, Qt.ItemDataRole.DisplayRole)
        == "Total Horas Extras"
    )

    # Datos en fila
    assert model.data(model.index(0, 0), Qt.ItemDataRole.DisplayRole) == 1
    assert model.data(model.index(0, 1), Qt.ItemDataRole.DisplayRole) == 101

    idx_nombre = model.index(0, 2)
    assert model.data(idx_nombre, Qt.ItemDataRole.DisplayRole) == "CARLOS PÉREZ"

    idx_dia1 = model.index(0, 3)  # Día 1
    assert model.data(idx_dia1, Qt.ItemDataRole.DisplayRole) == "08:00"

    idx_dia2 = model.index(0, 4)  # Día 2 (Retardo pendiente)
    assert model.data(idx_dia2, Qt.ItemDataRole.DisplayRole) == "07:30"
    color_bg = model.data(idx_dia2, Qt.ItemDataRole.BackgroundRole)
    assert isinstance(color_bg, QColor)
    assert color_bg.name().upper() == COLOR_PENDIENTE_FONDO.upper()

    color_fg = model.data(idx_dia2, Qt.ItemDataRole.ForegroundRole)
    assert isinstance(color_fg, QColor)

    tooltip = model.data(idx_dia2, Qt.ItemDataRole.ToolTipRole)
    assert "RETARDO" in tooltip

    # Día sin marcaje registrado -> "-"
    idx_dia3 = model.index(0, 5)
    assert model.data(idx_dia3, Qt.ItemDataRole.DisplayRole) == "-"

    # Totales de resumen
    assert model.data(model.index(0, 34), Qt.ItemDataRole.DisplayRole) == "15:30"
    assert model.data(model.index(0, 35), Qt.ItemDataRole.DisplayRole) == 2
    assert model.data(model.index(0, 36), Qt.ItemDataRole.DisplayRole) == 1
    assert model.data(model.index(0, 37), Qt.ItemDataRole.DisplayRole) == 0
    assert model.data(model.index(0, 38), Qt.ItemDataRole.DisplayRole) == 0
    assert model.data(model.index(0, 39), Qt.ItemDataRole.DisplayRole) == "00:20"
    assert model.data(model.index(0, 40), Qt.ItemDataRole.DisplayRole) == "03:00"
    assert isinstance(
        model.data(model.index(0, 39), Qt.ItemDataRole.BackgroundRole), QColor
    )
    assert isinstance(
        model.data(model.index(0, 40), Qt.ItemDataRole.BackgroundRole), QColor
    )
    assert "00:20" in model.data(model.index(0, 39), Qt.ItemDataRole.ToolTipRole)
    assert "03:00" in model.data(model.index(0, 40), Qt.ItemDataRole.ToolTipRole)

    # Alineaciones
    assert model.data(model.index(0, 3), Qt.ItemDataRole.TextAlignmentRole) is not None
    assert model.data(model.index(0, 0), Qt.ItemDataRole.TextAlignmentRole) is not None
    assert model.data(model.index(0, 34), Qt.ItemDataRole.TextAlignmentRole) is not None

    # Índices inválidos
    assert model.data(QModelIndex(), Qt.ItemDataRole.DisplayRole) is None
    assert (
        model.headerData(0, Qt.Orientation.Vertical, Qt.ItemDataRole.DisplayRole)
        is None
    )

    # Métodos auxiliares del modelo
    celda = model.obtener_celda_dto(0, 4)
    assert celda is not None
    assert celda.dia == 2
    assert celda.es_incidencia is True
    assert model.obtener_celda_dto(0, 99) is None
    assert model.obtener_fila_dto(99) is None


def test_dialogo_justificacion_validacion_en_caliente(app_qt: QApplication) -> None:
    """Verifica que el diálogo valide en tiempo real la longitud del motivo según el estado (RF-5)."""
    emp = Empleado(id=1, en_no=101, nombre_completo="CARLOS PÉREZ", cedula="V-11223344")
    jornada = JornadaDiaria(
        empleado_id=1,
        fecha=date(2026, 10, 2),
        entrada=time(8, 25),
        salida=time(17, 0),
        horas_netas=Decimal("7.58"),
        incidencia_detectada=TipoIncidencia.RETARDO,
        estado_auditoria=EstadoAuditoria.PENDIENTE,
    )
    celda = crear_celda_dto(emp, jornada)

    dialogo = DialogoJustificacion(celda_dto=celda)

    # Por defecto Justificado está marcado, pero motivo está vacío -> Botón Guardar deshabilitado
    assert dialogo.rb_justificado.isChecked()
    assert dialogo.btn_guardar.isEnabled() is False

    # Motivo con menos de 3 caracteres útiles -> Deshabilitado
    dialogo.txt_motivo.setPlainText("  ab  ")
    assert dialogo.btn_guardar.isEnabled() is False

    # Motivo válido (>= 3 caracteres) -> Habilitado
    dialogo.txt_motivo.setPlainText("Presentó constancia del IVSS")
    assert dialogo.btn_guardar.isEnabled() is True

    # Cambiar a Injustificado -> El motivo es opcional, Guardar se habilita
    dialogo.rb_injustificado.setChecked(True)
    dialogo.txt_motivo.setPlainText("")
    assert dialogo.btn_guardar.isEnabled() is True

    # Motivo > 250 caracteres -> Deshabilitado
    dialogo.txt_motivo.setPlainText("A" * 251)
    assert dialogo.btn_guardar.isEnabled() is False


def test_doble_clic_fila_con_incidencia_abre_dialogo(app_qt: QApplication) -> None:
    """REQUISITO CLAVE: Doble clic en celda/fila con incidencia abre el QDialog y actualiza la matriz."""
    emp = Empleado(id=1, en_no=101, nombre_completo="CARLOS PÉREZ", cedula="V-11223344")
    jornada_retardo = JornadaDiaria(
        empleado_id=1,
        fecha=date(2026, 10, 2),
        entrada=time(8, 25),
        salida=time(17, 0),
        horas_netas=Decimal("7.58"),
        incidencia_detectada=TipoIncidencia.RETARDO,
        estado_auditoria=EstadoAuditoria.PENDIENTE,
    )

    celda = crear_celda_dto(emp, jornada_retardo)
    resumen = ResumenMensualEmpleado(
        empleado_id=1,
        total_horas_trabajadas=Decimal("7.58"),
        dias_asistidos=1,
        retardos_penalizables=1,
        retardos_justificados=0,
    )
    fila = FilaEmpleadoDTO(
        empleado=emp,
        dias={2: celda},
        resumen=resumen,
    )

    ventana = VentanaPrincipal()
    ventana.cargar_datos(dias_del_mes=31, filas=[fila])

    # Columna 4 corresponde al Día 2 (cols 0, 1, 2 son N°, Cédula/ID, Empleado; col 3 es Día 1)
    indice_dia_2 = ventana.modelo_tabla.index(0, 4)

    # Simular que el usuario aprueba el diálogo con motivo válido
    with (
        patch.object(DialogoJustificacion, "exec", return_value=1) as mock_exec,
        patch.object(
            DialogoJustificacion,
            "obtener_resultado",
            return_value=(
                EstadoAuditoria.JUSTIFICADO,
                "Permiso de gerencia aprobado",
            ),
        ),
    ):
        ventana.on_tabla_doble_clic(indice_dia_2)

        assert mock_exec.called

    # Verificar que el modelo se actualizó a JUSTIFICADO
    celda_actualizada = ventana.modelo_tabla.obtener_celda_dto(0, 4)
    assert celda_actualizada is not None
    assert celda_actualizada.jornada.estado_auditoria == EstadoAuditoria.JUSTIFICADO
    assert (
        celda_actualizada.jornada.motivo_justificacion == "Permiso de gerencia aprobado"
    )
    assert celda_actualizada.color_fondo == COLOR_JUSTIFICADO_FONDO

    # ¡El retardo justificado ahora no penaliza en el resumen!
    resumen_actualizado = ventana.modelo_tabla.obtener_fila_dto(0).resumen
    assert resumen_actualizado.retardos_penalizables == 0
    assert resumen_actualizado.retardos_justificados == 1


def test_dialogo_justificacion_reversion(app_qt: QApplication) -> None:
    """Verifica que limpiar/revertir una incidencia justificada la regrese a PENDIENTE."""
    emp = Empleado(id=1, en_no=101, nombre_completo="CARLOS PÉREZ", cedula="V-11223344")
    jornada_just = JornadaDiaria(
        empleado_id=1,
        fecha=date(2026, 10, 2),
        entrada=time(8, 25),
        salida=time(17, 0),
        horas_netas=Decimal("7.58"),
        incidencia_detectada=TipoIncidencia.RETARDO,
        estado_auditoria=EstadoAuditoria.JUSTIFICADO,
        motivo_justificacion="Permiso previo",
    )
    celda = crear_celda_dto(emp, jornada_just)

    dialogo = DialogoJustificacion(celda_dto=celda)
    assert not dialogo.btn_revertir.isHidden()

    # Al presionar revertir, marca revertido=True y cierra
    dialogo.on_revertir_click()
    assert dialogo.fue_revertido is True


def test_doble_clic_en_columna_empleado_abre_primera_incidencia(
    app_qt: QApplication,
) -> None:
    """Verifica que hacer doble clic en el nombre del empleado abra la primera incidencia de la fila."""
    emp = Empleado(id=1, en_no=101, nombre_completo="CARLOS PÉREZ", cedula="V-11223344")
    jornada_ret = JornadaDiaria(
        empleado_id=1,
        fecha=date(2026, 10, 5),
        entrada=time(8, 25),
        salida=time(17, 0),
        horas_netas=Decimal("7.58"),
        incidencia_detectada=TipoIncidencia.RETARDO,
        estado_auditoria=EstadoAuditoria.PENDIENTE,
    )
    celda = crear_celda_dto(emp, jornada_ret)
    fila = FilaEmpleadoDTO(
        empleado=emp,
        dias={5: celda},
        resumen=ResumenMensualEmpleado(empleado_id=1, retardos_penalizables=1),
    )

    ventana = VentanaPrincipal()
    ventana.cargar_datos(dias_del_mes=31, filas=[fila])

    # Columna 2 es 'Empleado'
    indice_empleado = ventana.modelo_tabla.index(0, 2)

    with patch.object(DialogoJustificacion, "exec", return_value=0) as mock_exec:
        ventana.on_tabla_doble_clic(indice_empleado)
        assert mock_exec.called


def test_doble_clic_en_dia_sin_incidencia_no_abre_dialogo(app_qt: QApplication) -> None:
    """Verifica que hacer doble clic en un día normal (REGULAR) no abra el diálogo modal."""
    emp = Empleado(id=1, en_no=101, nombre_completo="CARLOS PÉREZ")
    jornada_reg = JornadaDiaria(
        empleado_id=1,
        fecha=date(2026, 10, 1),
        entrada=time(8, 0),
        salida=time(17, 0),
        horas_netas=Decimal("8.00"),
        incidencia_detectada=TipoIncidencia.REGULAR,
    )
    celda = crear_celda_dto(emp, jornada_reg)
    fila = FilaEmpleadoDTO(
        empleado=emp,
        dias={1: celda},
        resumen=ResumenMensualEmpleado(empleado_id=1),
    )

    ventana = VentanaPrincipal()
    ventana.cargar_datos(dias_del_mes=31, filas=[fila])

    indice_dia_1 = ventana.modelo_tabla.index(0, 3)
    with patch.object(DialogoJustificacion, "exec") as mock_exec:
        ventana.on_tabla_doble_clic(indice_dia_1)
        assert not mock_exec.called


def test_panel_detalle_y_botones_justificar_revertir(app_qt: QApplication) -> None:
    """Verifica que el panel de detalle actualice la información y ejecute justificar/revertir."""
    emp = Empleado(id=1, en_no=101, nombre_completo="CARLOS PÉREZ", cedula="V-11223344")
    jornada = JornadaDiaria(
        empleado_id=1,
        fecha=date(2026, 10, 2),
        entrada=time(8, 30),
        salida=time(17, 0),
        horas_netas=Decimal("7.50"),
        incidencia_detectada=TipoIncidencia.RETARDO,
        estado_auditoria=EstadoAuditoria.JUSTIFICADO,
        motivo_justificacion="Cita previa",
    )
    celda = crear_celda_dto(emp, jornada)
    fila = FilaEmpleadoDTO(
        empleado=emp,
        dias={2: celda},
        resumen=ResumenMensualEmpleado(empleado_id=1, retardos_justificados=1),
    )

    ventana = VentanaPrincipal()
    ventana.cargar_datos(dias_del_mes=31, filas=[fila])

    # 1. Clic simple en celda
    idx_dia = ventana.modelo_tabla.index(0, 4)
    ventana.on_tabla_clic(idx_dia)
    assert ventana.panel_detalle.celda_actual == celda
    assert ventana.panel_detalle.btn_justificar.isEnabled() is True
    assert ventana.panel_detalle.btn_revertir.isEnabled() is True

    # 2. Reversión desde botón del panel
    ventana.on_solicitar_reversion_detalle()
    celda_post_revert = ventana.modelo_tabla.obtener_celda_dto(0, 4)
    assert celda_post_revert.jornada.estado_auditoria == EstadoAuditoria.PENDIENTE

    # 3. Justificación desde botón del panel
    with (
        patch.object(DialogoJustificacion, "exec", return_value=1),
        patch.object(
            DialogoJustificacion,
            "obtener_resultado",
            return_value=(EstadoAuditoria.JUSTIFICADO, "Justificado nuevamente"),
        ),
    ):
        ventana.on_solicitar_justificacion_detalle()

    celda_post_just = ventana.modelo_tabla.obtener_celda_dto(0, 4)
    assert celda_post_just.jornada.estado_auditoria == EstadoAuditoria.JUSTIFICADO


def test_dialogo_justificacion_carga_injustificado_previo(app_qt: QApplication) -> None:
    """Verifica que un diálogo precargue correctamente el estado INJUSTIFICADO."""
    emp = Empleado(id=1, en_no=101, nombre_completo="CARLOS PÉREZ")
    jornada = JornadaDiaria(
        empleado_id=1,
        fecha=date(2026, 10, 2),
        horas_netas=Decimal("0.00"),
        incidencia_detectada=TipoIncidencia.INASISTENCIA,
        estado_auditoria=EstadoAuditoria.INJUSTIFICADO,
        motivo_justificacion="No avisó",
    )
    celda = crear_celda_dto(emp, jornada)
    dialogo = DialogoJustificacion(celda_dto=celda)
    assert dialogo.rb_injustificado.isChecked()
    assert dialogo.txt_motivo.toPlainText() == "No avisó"
    assert not dialogo.btn_revertir.isHidden()

    estado, motivo = dialogo.obtener_resultado()
    assert estado == EstadoAuditoria.INJUSTIFICADO
    assert motivo == "No avisó"


def test_dialogo_directorio(app_qt: QApplication, db_memoria) -> None:
    """Verifica la carga y edición de personal en el diálogo modal de Directorio."""
    from unittest.mock import patch

    from src.db.repositorio_empleados import RepositorioEmpleados
    from src.ui.dialogos.dialogo_directorio import DialogoDirectorio

    repo = RepositorioEmpleados(db_memoria)
    repo.obtener_o_crear(en_no=101, nombre_por_defecto="ANA GÓMEZ")

    dialogo = DialogoDirectorio(conexion=db_memoria)
    assert dialogo.tabla.rowCount() >= 1

    # Seleccionar fila
    dialogo.tabla.selectRow(0)
    assert dialogo.txt_enno.text() == "101"
    assert dialogo.txt_nombre.text() == "ANA GÓMEZ"
    assert dialogo.btn_guardar.isEnabled() is True

    # Cambiar estado a Inactivo y guardar
    dialogo.combo_estado.setCurrentIndex(1)
    with patch("PySide6.QtWidgets.QMessageBox.information"):
        dialogo._on_guardar()

    emp_actualizado = repo.obtener_por_enno(101)
    assert emp_actualizado is not None
    assert emp_actualizado.activo is False


def test_dialogo_configuracion(app_qt: QApplication, db_memoria) -> None:
    """Verifica la edición y guardado de horarios y feriados en el diálogo de configuración."""
    from PySide6.QtCore import QDate

    from src.ui.dialogos.dialogo_configuracion import DialogoConfiguracion

    dialogo = DialogoConfiguracion(conexion=db_memoria)
    assert dialogo.spin_tol_entrada.value() == 10
    assert dialogo.spin_desc_almuerzo.value() == 60

    filas_iniciales = dialogo.tabla_feriados.rowCount()

    # 1. Agregar feriado de un solo día
    dialogo.date_feriado.setDate(QDate(2026, 11, 10))
    dialogo.date_feriado_hasta.setDate(QDate(2026, 11, 10))
    dialogo.txt_desc_feriado.setText("Día de Prueba Individual")
    dialogo._on_agregar_feriado()
    assert dialogo.tabla_feriados.rowCount() == filas_iniciales + 1

    # 2. Agregar feriado por rango (3 días: 15, 16 y 17 de noviembre)
    dialogo.date_feriado.setDate(QDate(2026, 11, 15))
    dialogo.date_feriado_hasta.setDate(QDate(2026, 11, 17))
    dialogo.txt_desc_feriado.setText("Asueto Multidía")
    dialogo._on_agregar_feriado()
    assert dialogo.tabla_feriados.rowCount() == filas_iniciales + 4

    # 3. Eliminar feriados seleccionados
    dialogo.tabla_feriados.selectAll()
    dialogo._on_eliminar_feriado()
    assert dialogo.tabla_feriados.rowCount() == 0


def test_ventana_principal_exportar_excel(
    app_qt: QApplication, db_memoria, tmp_path, monkeypatch
) -> None:
    """Verifica que la exportación a Excel desde la ventana principal guarde efectivamente el archivo."""
    import openpyxl
    from PySide6.QtWidgets import QFileDialog, QMessageBox

    from src.db.repositorio_empleados import RepositorioEmpleados
    from src.db.repositorio_marcajes import RepositorioMarcajes
    from src.ui.main_window import VentanaPrincipal

    repo_emp = RepositorioEmpleados(db_memoria)
    repo_emp.obtener_o_crear(en_no=101, nombre_por_defecto="PEDRO PEREZ")

    repo_marcajes = RepositorioMarcajes(db_memoria)
    repo_marcajes.insertar_masivo(
        [
            (101, "2026-10-01 08:00:00", 1),
            (101, "2026-10-01 17:00:00", 1),
        ]
    )

    ventana = VentanaPrincipal(conexion=db_memoria)
    ventana.spin_anio.setValue(2026)
    ventana.combo_mes.setCurrentIndex(9)  # Octubre
    ventana.recargar_datos_periodo()

    assert ventana.modelo_tabla is not None
    assert len(ventana.modelo_tabla.filas) == 1

    archivo_salida = tmp_path / "Reporte_Prueba_Export.xlsx"

    # Interceptar QFileDialog y QMessageBox
    monkeypatch.setattr(
        QFileDialog,
        "getSaveFileName",
        lambda *args, **kwargs: (str(archivo_salida), "xlsx"),
    )
    monkeypatch.setattr(QMessageBox, "information", lambda *args, **kwargs: None)
    monkeypatch.setattr(QMessageBox, "critical", lambda *args, **kwargs: None)

    ventana.on_exportar_excel()

    # Validar que el archivo fue creado en disco y es un Excel válido
    assert archivo_salida.exists()
    assert archivo_salida.stat().st_size > 0

    wb = openpyxl.load_workbook(archivo_salida)
    assert "Matriz Mensual" in wb.sheetnames
    assert "Detalle de Incidencias" in wb.sheetnames
    wb.close()


def test_dialogo_purga_registros(app_qt: QApplication, db_memoria, monkeypatch) -> None:
    """Verifica la validación por palabra clave BORRAR y ejecución de purga con respaldo."""
    from unittest.mock import patch

    from src.db.repositorio_empleados import RepositorioEmpleados
    from src.db.repositorio_marcajes import RepositorioMarcajes
    from src.ui.dialogos.dialogo_purga import DialogoPurgaRegistros

    repo_emp = RepositorioEmpleados(db_memoria)
    repo_emp.obtener_o_crear(en_no=101, nombre_por_defecto="ANA PÉREZ")

    repo_mar = RepositorioMarcajes(db_memoria)
    repo_mar.insertar_masivo([(101, "2026-10-01 08:00:00", 1)])

    dlg = DialogoPurgaRegistros(
        conexion=db_memoria,
        ruta_db=None,
        anio=2026,
        mes=10,
        mes_nombre="Octubre",
    )
    # 1. El botón de ejecución está deshabilitado inicialmente
    assert dlg.btn_ejecutar.isEnabled() is False

    # 2. Texto incorrecto no habilita el botón
    dlg.txt_confirmacion.setText("borrar")
    assert dlg.btn_ejecutar.isEnabled() is False

    # 3. Palabra exacta 'BORRAR' habilita el botón
    dlg.txt_confirmacion.setText("BORRAR")
    assert dlg.btn_ejecutar.isEnabled() is True

    # 4. Ejecutar la purga del período
    with patch("PySide6.QtWidgets.QMessageBox.information"):
        dlg._on_ejecutar_purga()

    # Verificar que los marcajes del mes fueron eliminados
    agrup = repo_mar.obtener_por_mes_agrupados_por_empleado_y_dia(2026, 10)
    assert len(agrup) == 0


def test_flujo_prejustificacion_quincenal_y_adaptacion(
    app_qt: QApplication, db_memoria
) -> None:
    """Verifica que RRHH pueda justificar en una plantilla vacía y que al importar el .txt se mantenga."""
    from src.core.models import EstadoAuditoria
    from src.db.repositorio_empleados import RepositorioEmpleados
    from src.db.repositorio_justificaciones import RepositorioJustificaciones
    from src.db.repositorio_marcajes import RepositorioMarcajes
    from src.ui.main_window import VentanaPrincipal

    # 1. Crear empleado sin marcajes en diciembre
    repo_emp = RepositorioEmpleados(db_memoria)
    emp = repo_emp.obtener_o_crear(en_no=105, nombre_por_defecto="CARLOS REQUENA")

    ventana = VentanaPrincipal(conexion=db_memoria)
    ventana.spin_anio.setValue(2026)
    ventana.combo_mes.setCurrentIndex(11)  # Diciembre
    ventana.recargar_datos_periodo()

    assert ventana.modelo_tabla is not None
    assert len(ventana.modelo_tabla.filas) == 1

    # 2. RRHH pre-justifica el día 3 de diciembre (jueves) antes de tener marcajes
    repo_just = RepositorioJustificaciones(db_memoria)
    fec_3 = date(2026, 12, 3)
    repo_just.guardar_o_actualizar(
        empleado_id=emp.id,  # type: ignore[arg-type]
        fecha=fec_3,
        estado=EstadoAuditoria.JUSTIFICADO,
        motivo="Reposo médico avalado por IVSS",
    )
    ventana.recargar_datos_periodo()

    celda_dia_3 = ventana.modelo_tabla.obtener_celda_dto(0, 5)  # Columna día 3
    assert celda_dia_3 is not None
    assert celda_dia_3.jornada.estado_auditoria == EstadoAuditoria.JUSTIFICADO
    assert celda_dia_3.texto_mostrado == "FJ"

    # 3. Llega la quincena e importan marcajes donde el empleado llegó con retardo (08:35 a 17:00)
    repo_mar = RepositorioMarcajes(db_memoria)
    repo_mar.insertar_masivo(
        [
            (105, "2026-12-03 08:35:00", 1),
            (105, "2026-12-03 17:00:00", 1),
        ]
    )
    ventana.recargar_datos_periodo()

    # 4. La justificación previa se adaptó al retardo: sigue JUSTIFICADO y conserva el motivo
    celda_adaptada = ventana.modelo_tabla.obtener_celda_dto(0, 5)
    assert celda_adaptada is not None
    assert celda_adaptada.jornada.estado_auditoria == EstadoAuditoria.JUSTIFICADO
    assert (
        celda_adaptada.jornada.motivo_justificacion == "Reposo médico avalado por IVSS"
    )
    assert celda_adaptada.color_fondo == "#EFF6FF"


def test_ui_columnas_horas_retraso_y_horas_extras_end_to_end(
    app_qt: QApplication, db_memoria
) -> None:
    """Verifica el flujo completo en UI para Total Horas Retraso (desde 8:10) y Total Horas Extras (tras 17:00)."""
    from src.db.repositorio_empleados import RepositorioEmpleados
    from src.db.repositorio_marcajes import RepositorioMarcajes

    repo_emp = RepositorioEmpleados(db_memoria)
    repo_emp.obtener_o_crear(en_no=201, nombre_por_defecto="ELENA VARGAS")

    repo_mar = RepositorioMarcajes(db_memoria)
    repo_mar.insertar_masivo(
        [
            # Lunes 2 nov: entra 08:25 (15m retraso desde 8:10) y sale 20:00 (3h extras tras 17:00)
            (201, "2026-11-02 08:25:00", 1),
            (201, "2026-11-02 20:00:00", 1),
        ]
    )

    ventana = VentanaPrincipal(conexion=db_memoria)
    ventana.spin_anio.setValue(2026)
    ventana.combo_mes.setCurrentIndex(10)  # Noviembre (30 días)
    ventana.recargar_datos_periodo()

    model = ventana.modelo_tabla
    assert model is not None
    # Columnas resumen en Noviembre (30 días): inicio en col 33
    # 33=Total Horas, 34=Días Asistidos, 35=Retardos, 36=Faltas Just, 37=Faltas Inj, 38=Total Horas Retraso, 39=Total Horas Extras
    col_retraso = model.col_inicio_resumen + 5
    col_extras = model.col_inicio_resumen + 6

    assert (
        model.data(model.index(0, col_retraso), Qt.ItemDataRole.DisplayRole) == "00:15"
    )
    assert (
        model.data(model.index(0, col_extras), Qt.ItemDataRole.DisplayRole) == "03:00"
    )

    # Clic en el día 2 (col 4) actualiza el panel de detalle con Retraso y Extras
    ventana.on_tabla_clic(model.index(0, 4))
    assert "Retraso: 00:15" in ventana.panel_detalle.lbl_horas.text()
    assert "Extras: 03:00" in ventana.panel_detalle.lbl_horas.text()

    # Al justificar el retardo en UI, Total Horas Retraso baja a 00:00 pero Extras sigue en 03:00
    model.actualizar_justificacion_celda(
        0, 2, EstadoAuditoria.JUSTIFICADO, "Tráfico avalado por gerencia"
    )
    assert (
        model.data(model.index(0, col_retraso), Qt.ItemDataRole.DisplayRole) == "00:00"
    )
    assert (
        model.data(model.index(0, col_extras), Qt.ItemDataRole.DisplayRole) == "03:00"
    )

    # Al revertir la justificación, Total Horas Retraso vuelve intacto a 00:15
    model.limpiar_justificacion_celda(0, 2)
    assert (
        model.data(model.index(0, col_retraso), Qt.ItemDataRole.DisplayRole) == "00:15"
    )
    assert (
        model.data(model.index(0, col_extras), Qt.ItemDataRole.DisplayRole) == "03:00"
    )


def test_dialogo_directorio_edicion_multiple_por_lotes(
    app_qt: QApplication, db_memoria
) -> None:
    """Verifica que DialogoDirectorio permita modificar varios empleados y guardar todo al final en un lote."""
    from PySide6.QtWidgets import QComboBox

    from src.core.models import CondicionEmpleado
    from src.db.repositorio_empleados import RepositorioEmpleados
    from src.ui.dialogos.dialogo_directorio import DialogoDirectorio

    repo = RepositorioEmpleados(db_memoria)
    repo.obtener_o_crear(en_no=101, nombre_por_defecto="ANA GÓMEZ")
    repo.obtener_o_crear(en_no=102, nombre_por_defecto="LUIS PÉREZ")
    repo.obtener_o_crear(en_no=103, nombre_por_defecto="MARÍA LÓPEZ")

    dialogo = DialogoDirectorio(conexion=db_memoria)
    assert dialogo.tabla.rowCount() == 3
    assert "Sin cambios pendientes" in dialogo.lbl_cambios_pendientes.text()

    # 1. Modificar Empleado 101 desde el formulario (nombre + inactivo)
    dialogo.tabla.selectRow(0)
    dialogo.txt_nombre.setText("ANA GÓMEZ EDITADA")
    dialogo._on_formulario_editado()
    dialogo.combo_estado.setCurrentIndex(1)  # Inactivo

    # 2. Cambiar a Empleado 102 y modificar condición y estado directo en la tabla (sin guardar aún)
    cmb_cond_102 = dialogo.tabla.cellWidget(1, 2)
    cmb_est_102 = dialogo.tabla.cellWidget(1, 3)
    assert isinstance(cmb_cond_102, QComboBox)
    assert isinstance(cmb_est_102, QComboBox)
    cmb_cond_102.setCurrentIndex(1)  # Eventual
    cmb_est_102.setCurrentIndex(1)  # Inactivo

    # 3. Modificar Empleado 103 cambiando solo estado en tabla
    cmb_est_103 = dialogo.tabla.cellWidget(2, 3)
    assert isinstance(cmb_est_103, QComboBox)
    cmb_est_103.setCurrentIndex(1)  # Inactivo

    # Deben registrarse 3 cambios pendientes acumulados y ninguno en BD todavía
    assert (
        "3 empleado(s) con cambios sin guardar" in dialogo.lbl_cambios_pendientes.text()
    )
    assert dialogo.btn_descartar.isEnabled() is True
    assert repo.obtener_por_enno(101).activo is True  # type: ignore[union-attr]
    assert repo.obtener_por_enno(102).activo is True  # type: ignore[union-attr]
    assert repo.obtener_por_enno(103).activo is True  # type: ignore[union-attr]

    # Filtrar la tabla no pierde cambios pendientes
    dialogo.txt_buscar.setText("LUIS")
    assert dialogo.tabla.isRowHidden(0) is True
    assert dialogo.tabla.isRowHidden(1) is False
    assert (
        "3 empleado(s) con cambios sin guardar" in dialogo.lbl_cambios_pendientes.text()
    )
    dialogo.txt_buscar.clear()

    # Guardar los 3 empleados juntos en un solo clic
    with patch("PySide6.QtWidgets.QMessageBox.information"):
        guardado = dialogo._on_guardar()

    assert guardado is True
    assert "Sin cambios pendientes" in dialogo.lbl_cambios_pendientes.text()
    assert dialogo.btn_descartar.isEnabled() is False

    e1 = repo.obtener_por_enno(101)
    e2 = repo.obtener_por_enno(102)
    e3 = repo.obtener_por_enno(103)
    assert (
        e1 is not None
        and e1.nombre_completo == "ANA GÓMEZ EDITADA"
        and e1.activo is False
    )
    assert (
        e2 is not None
        and e2.condicion == CondicionEmpleado.EVENTUAL
        and e2.activo is False
    )
    assert e3 is not None and e3.activo is False
