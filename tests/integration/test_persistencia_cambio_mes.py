"""Prueba de integración: Persistencia de Justificaciones al cambiar de mes.

Valida que al registrar o auditar una justificación para un retardo en un mes (ej. Octubre 2026),
y posteriormente cambiar de mes (ej. Noviembre 2026) y regresar al mes original,
la justificación, el estado, el motivo y la exoneración de penalización persisten
intactos en la base de datos relacional SQLite y en la interfaz PySide6.
"""

import os
from datetime import date, datetime, time
from decimal import Decimal
from pathlib import Path

# Configurar ejecución Qt en modo headless para entornos de prueba
os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from src.core.detector_incidencias import (
    calcular_resumen_mensual,
    consolidar_jornada_diaria,
)
from src.core.models import (
    CondicionEmpleado,
    Empleado,
    EstadoAuditoria,
    JornadaDiaria,
    Justificacion,
    MarcajeCrudo,
    TipoIncidencia,
)
from src.db.connection import obtener_conexion
from src.db.migraciones import inicializar_base_datos
from src.ui.main_window import VentanaPrincipal
from src.ui.modelos_tabla import FilaEmpleadoDTO, crear_celda_dto


def test_persistencia_justificacion_al_cambiar_de_mes(tmp_path: Path) -> None:
    """Valida que una justificación de retardo en SQLite persista intacta al cambiar de mes."""
    # 1. Crear base de datos en disco temporal
    ruta_bd = tmp_path / "asistencia_prueba.sqlite"
    conn = obtener_conexion(ruta_bd)
    inicializar_base_datos(conn)

    cursor = conn.cursor()

    # 2. Registrar empleado
    cursor.execute(
        """
        INSERT INTO empleados (id, en_no, cedula, nombre_completo, condicion, activo)
        VALUES (1, 101, 'V-11223344', 'JUAN PÉREZ', 'Fijo', 1);
        """
    )

    # 3. Registrar marcajes crudos de Octubre 2026
    # Día 2026-10-05 (Lunes): Entrada con retardo a las 08:25 (límite con tolerancia es 08:10), Salida 17:00
    marcajes_octubre = [
        MarcajeCrudo(
            en_no=101, fecha_hora=datetime(2026, 10, 5, 8, 25, 0), modo=1, id=1
        ),
        MarcajeCrudo(
            en_no=101, fecha_hora=datetime(2026, 10, 5, 17, 0, 0), modo=1, id=2
        ),
    ]
    for m in marcajes_octubre:
        cursor.execute(
            "INSERT INTO marcajes_crudos (id, en_no, fecha_hora, modo) VALUES (?, ?, ?, ?)",
            (m.id, m.en_no, m.fecha_hora.strftime("%Y-%m-%d %H:%M:%S"), m.modo),
        )

    # 4. Registrar marcajes crudos de Noviembre 2026
    # Día 2026-11-04 (Miércoles): Jornada regular puntual 08:00 a 17:00
    marcajes_noviembre = [
        MarcajeCrudo(
            en_no=101, fecha_hora=datetime(2026, 11, 4, 8, 0, 0), modo=1, id=3
        ),
        MarcajeCrudo(
            en_no=101, fecha_hora=datetime(2026, 11, 4, 17, 0, 0), modo=1, id=4
        ),
    ]
    for m in marcajes_noviembre:
        cursor.execute(
            "INSERT INTO marcajes_crudos (id, en_no, fecha_hora, modo) VALUES (?, ?, ?, ?)",
            (m.id, m.en_no, m.fecha_hora.strftime("%Y-%m-%d %H:%M:%S"), m.modo),
        )
    conn.commit()

    # 5. Comprobar que inicialmente el 2026-10-05 es un RETARDO en estado PENDIENTE
    jornada_inicial = consolidar_jornada_diaria(
        empleado_id=1,
        fecha=date(2026, 10, 5),
        marcajes_crudos=marcajes_octubre,
        justificacion=None,
    )
    assert jornada_inicial.incidencia_detectada == TipoIncidencia.RETARDO
    assert jornada_inicial.estado_auditoria == EstadoAuditoria.PENDIENTE

    resumen_inicial = calcular_resumen_mensual(1, [jornada_inicial])
    assert resumen_inicial.retardos_penalizables == 1
    assert resumen_inicial.retardos_justificados == 0

    # 6. Analista de RRHH justifica el retardo de Octubre con motivo obligatorio
    motivo_justificacion = "Consulta médica en seguro social amparada con reposo"
    cursor.execute(
        """
        INSERT INTO justificaciones (empleado_id, fecha, estado, motivo)
        VALUES (1, '2026-10-05', 'JUSTIFICADO', ?);
        """,
        (motivo_justificacion,),
    )
    conn.commit()

    # 7. SIMULAR CAMBIO DE MES A NOVIEMBRE 2026
    # Al consultar las justificaciones de Noviembre, no debe figurar la de Octubre
    cursor.execute(
        """
        SELECT * FROM justificaciones
        WHERE empleado_id = 1 AND fecha >= '2026-11-01' AND fecha <= '2026-11-30';
        """
    )
    justificaciones_nov = cursor.fetchall()
    assert len(justificaciones_nov) == 0, (
        "Noviembre no debe tener justificaciones de otros meses."
    )

    # Procesar Noviembre
    jornada_nov = consolidar_jornada_diaria(
        empleado_id=1,
        fecha=date(2026, 11, 4),
        marcajes_crudos=marcajes_noviembre,
        justificacion=None,
    )
    assert jornada_nov.incidencia_detectada == TipoIncidencia.REGULAR
    assert jornada_nov.estado_auditoria is None

    resumen_nov = calcular_resumen_mensual(1, [jornada_nov])
    assert resumen_nov.retardos_penalizables == 0
    assert resumen_nov.retardos_justificados == 0

    # 8. REGRESAR AL MES DE OCTUBRE 2026 Y VERIFICAR PERSISTENCIA
    # Consultar la justificación en SQLite para Octubre 2026
    cursor.execute(
        """
        SELECT fecha, estado, motivo FROM justificaciones
        WHERE empleado_id = 1 AND fecha >= '2026-10-01' AND fecha <= '2026-10-31';
        """
    )
    filas_just = cursor.fetchall()
    assert len(filas_just) == 1, "La justificación de Octubre debe persistir en la BD."
    fila_just = filas_just[0]

    assert fila_just["fecha"] == "2026-10-05"
    assert fila_just["estado"] == "JUSTIFICADO"
    assert fila_just["motivo"] == motivo_justificacion

    # Reconstruir objeto Justificacion desde SQLite
    just_recargada = Justificacion(
        empleado_id=1,
        fecha=date(2026, 10, 5),
        estado=EstadoAuditoria(fila_just["estado"]),
        motivo=fila_just["motivo"],
    )

    # Re-consolidar jornada de Octubre con los datos persistidos en SQLite
    jornada_octubre_recargada = consolidar_jornada_diaria(
        empleado_id=1,
        fecha=date(2026, 10, 5),
        marcajes_crudos=marcajes_octubre,
        justificacion=just_recargada,
    )

    # Aserciones críticas de persistencia e impacto en nómina:
    assert jornada_octubre_recargada.incidencia_detectada == TipoIncidencia.RETARDO
    assert jornada_octubre_recargada.estado_auditoria == EstadoAuditoria.JUSTIFICADO
    assert jornada_octubre_recargada.motivo_justificacion == motivo_justificacion

    resumen_octubre_recargado = calcular_resumen_mensual(1, [jornada_octubre_recargada])
    # Un retardo justificado NO debe sumar a retardos penalizables:
    assert resumen_octubre_recargado.retardos_penalizables == 0
    assert resumen_octubre_recargado.retardos_justificados == 1

    # 9. Verificar inmutabilidad de los marcajes crudos
    cursor.execute("SELECT COUNT(*) as total FROM marcajes_crudos;")
    total_marcajes = cursor.fetchone()["total"]
    assert total_marcajes == 4, (
        "Los marcajes crudos jamás deben ser modificados ni borrados."
    )

    conn.close()


def test_persistencia_ui_al_conmutar_mes() -> None:
    """Valida la conmutación de meses en la interfaz PySide6 conservando el estado justificado."""
    _app = QApplication.instance() or QApplication([])

    ventana = VentanaPrincipal()

    emp = Empleado(
        id=1,
        en_no=101,
        cedula="V-11223344",
        nombre_completo="JUAN PÉREZ",
        condicion=CondicionEmpleado.FIJO,
        activo=True,
    )

    # 1. Crear jornada justificada para Octubre
    jornada_oct = JornadaDiaria(
        empleado_id=1,
        fecha=date(2026, 10, 5),
        entrada=time(8, 25),
        salida=time(17, 0),
        horas_brutas=Decimal("8.58"),
        horas_netas=Decimal("7.58"),
        incidencia_detectada=TipoIncidencia.RETARDO,
        estado_auditoria=EstadoAuditoria.JUSTIFICADO,
        motivo_justificacion="Cita médica justificada",
    )
    celda_oct_5 = crear_celda_dto(emp, jornada_oct)
    resumen_oct = calcular_resumen_mensual(1, [jornada_oct])
    fila_octubre = FilaEmpleadoDTO(
        empleado=emp,
        dias={5: celda_oct_5},
        resumen=resumen_oct,
    )

    # Cargar Octubre en la UI
    ventana.combo_mes.setCurrentIndex(9)  # Octubre
    ventana.cargar_datos(dias_del_mes=31, filas=[fila_octubre])

    celda_ui_oct = ventana.modelo_tabla.obtener_celda_dto(0, 3 + 4)  # Columna día 5
    assert celda_ui_oct is not None
    assert celda_ui_oct.jornada.estado_auditoria == EstadoAuditoria.JUSTIFICADO
    assert celda_ui_oct.jornada.motivo_justificacion == "Cita médica justificada"
    # Color azul corporativo para justificado
    color_fondo = ventana.modelo_tabla.data(
        ventana.modelo_tabla.index(0, 3 + 4), Qt.ItemDataRole.BackgroundRole
    )
    assert color_fondo.name().lower() == "#eff6ff"

    # 2. Conmutar a Noviembre en la UI
    ventana.combo_mes.setCurrentIndex(10)  # Noviembre
    jornada_nov = JornadaDiaria(
        empleado_id=1,
        fecha=date(2026, 11, 4),
        entrada=time(8, 0),
        salida=time(17, 0),
        horas_brutas=Decimal("9.00"),
        horas_netas=Decimal("8.00"),
        incidencia_detectada=TipoIncidencia.REGULAR,
        estado_auditoria=None,
    )
    celda_nov_4 = crear_celda_dto(emp, jornada_nov)
    resumen_nov = calcular_resumen_mensual(1, [jornada_nov])
    fila_noviembre = FilaEmpleadoDTO(
        empleado=emp,
        dias={4: celda_nov_4},
        resumen=resumen_nov,
    )
    ventana.cargar_datos(dias_del_mes=30, filas=[fila_noviembre])

    # En Noviembre, día 5 no está justificado
    celda_ui_nov = ventana.modelo_tabla.obtener_celda_dto(0, 3 + 4)
    assert (
        celda_ui_nov is None
        or celda_ui_nov.jornada.estado_auditoria != EstadoAuditoria.JUSTIFICADO
    )

    # 3. Conmutar nuevamente a Octubre en la UI
    ventana.combo_mes.setCurrentIndex(9)  # Volver a Octubre
    ventana.cargar_datos(dias_del_mes=31, filas=[fila_octubre])

    celda_ui_oct_recargada = ventana.modelo_tabla.obtener_celda_dto(0, 3 + 4)
    assert celda_ui_oct_recargada is not None
    assert (
        celda_ui_oct_recargada.jornada.estado_auditoria == EstadoAuditoria.JUSTIFICADO
    )
    assert (
        celda_ui_oct_recargada.jornada.motivo_justificacion == "Cita médica justificada"
    )
    color_recargado = ventana.modelo_tabla.data(
        ventana.modelo_tabla.index(0, 3 + 4), Qt.ItemDataRole.BackgroundRole
    )
    assert color_recargado.name().lower() == "#eff6ff"
