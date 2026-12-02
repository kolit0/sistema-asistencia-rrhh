"""Pruebas de integración del Servicio Exportador de Excel Especializado (T4 / RF-7)."""

from datetime import date, time
from decimal import Decimal
from pathlib import Path

import openpyxl

from src.core.models import (
    CondicionEmpleado,
    Empleado,
    EstadoAuditoria,
    JornadaDiaria,
    TipoIncidencia,
)
from src.services.servicio_exportador_excel import (
    exportar_reporte_excel,
    sanitizar_motivo_excel,
)


def test_sanitizar_motivo_excel() -> None:
    """Verifica la sanitización de saltos de línea, tabulaciones y espacios en el motivo."""
    assert (
        sanitizar_motivo_excel("  Llegó tarde\npor lluvia\r\ny tráfico\t  ")
        == "Llegó tarde por lluvia y tráfico"
    )
    assert sanitizar_motivo_excel("") == "Sin justificativo"
    assert sanitizar_motivo_excel(None) == "Sin justificativo"
    assert sanitizar_motivo_excel("   ") == "Sin justificativo"


def test_generar_libro_excel_dos_hojas_y_columnas(tmp_path: Path) -> None:
    """Verifica que el archivo XLSX contenga exactamente 2 hojas y las columnas requeridas (RF-7)."""
    # 1. Crear empleados de prueba
    emp1 = Empleado(
        id=1,
        en_no=101,
        nombre_completo="CARLOS PÉREZ",
        cedula="V-11223344",
        condicion=CondicionEmpleado.FIJO,
    )
    emp2 = Empleado(
        id=2,
        en_no=102,
        nombre_completo="MARÍA RODRÍGUEZ",
        cedula="V-22334455",
        condicion=CondicionEmpleado.FIJO,
    )
    emp3 = Empleado(
        id=3,
        en_no=103,
        nombre_completo="JUAN GARCÍA",
        cedula="V-33445566",
        condicion=CondicionEmpleado.EVENTUAL,
    )
    empleados = [emp1, emp2, emp3]

    # 2. Crear jornadas de prueba para Octubre 2026 (31 días)
    # Carlos: 1 regular, 1 retardo justificado, 1 retardo pendiente
    jornadas_carlos = [
        JornadaDiaria(
            empleado_id=1,
            fecha=date(2026, 10, 1),
            entrada=time(8, 0),
            salida=time(17, 0),
            horas_brutas=Decimal("9.00"),
            horas_netas=Decimal("8.00"),
            incidencia_detectada=TipoIncidencia.REGULAR,
        ),
        JornadaDiaria(
            empleado_id=1,
            fecha=date(2026, 10, 2),
            entrada=time(8, 25),
            salida=time(17, 0),
            horas_brutas=Decimal("8.58"),
            horas_netas=Decimal("7.58"),
            incidencia_detectada=TipoIncidencia.RETARDO,
            estado_auditoria=EstadoAuditoria.JUSTIFICADO,
            motivo_justificacion="Consulta en IVSS avalada",
            horas_retraso=Decimal("0.25"),
            segundos_retraso=900,
        ),
        JornadaDiaria(
            empleado_id=1,
            fecha=date(2026, 10, 5),
            entrada=time(8, 30),
            salida=time(20, 0),
            horas_brutas=Decimal("11.50"),
            horas_netas=Decimal("7.50"),
            incidencia_detectada=TipoIncidencia.RETARDO,
            estado_auditoria=EstadoAuditoria.PENDIENTE,
            horas_retraso=Decimal("0.33"),
            segundos_retraso=1200,
            horas_extras=Decimal("3.00"),
            segundos_extras=10800,
        ),
    ]

    # María: 1 inasistencia justificada, 1 inasistencia injustificada, 1 huérfano pendiente
    jornadas_maria = [
        JornadaDiaria(
            empleado_id=2,
            fecha=date(2026, 10, 1),
            entrada=None,
            salida=None,
            horas_brutas=Decimal("0.00"),
            horas_netas=Decimal("0.00"),
            incidencia_detectada=TipoIncidencia.INASISTENCIA,
            estado_auditoria=EstadoAuditoria.JUSTIFICADO,
            motivo_justificacion="Reposo médico 24h",
        ),
        JornadaDiaria(
            empleado_id=2,
            fecha=date(2026, 10, 2),
            entrada=None,
            salida=None,
            horas_brutas=Decimal("0.00"),
            horas_netas=Decimal("0.00"),
            incidencia_detectada=TipoIncidencia.INASISTENCIA,
            estado_auditoria=EstadoAuditoria.INJUSTIFICADO,
            motivo_justificacion="Sin justificativo",
        ),
        JornadaDiaria(
            empleado_id=2,
            fecha=date(2026, 10, 5),
            entrada=time(8, 0),
            salida=None,
            horas_brutas=Decimal("0.00"),
            horas_netas=Decimal("0.00"),
            incidencia_detectada=TipoIncidencia.MARCAJE_HUERFANO,
            estado_auditoria=EstadoAuditoria.PENDIENTE,
        ),
    ]

    # Juan: 1 sábado con jornada especial asistida
    jornadas_juan = [
        JornadaDiaria(
            empleado_id=3,
            fecha=date(2026, 10, 3),  # Sábado
            entrada=time(8, 0),
            salida=time(12, 0),
            horas_brutas=Decimal("4.00"),
            horas_netas=Decimal("4.00"),
            incidencia_detectada=TipoIncidencia.JORNADA_ESPECIAL,
        )
    ]

    jornadas_map = {
        1: jornadas_carlos,
        2: jornadas_maria,
        3: jornadas_juan,
    }

    archivo_salida = tmp_path / "Reporte_Asistencia_Octubre_2026.xlsx"

    # 3. Exportar a Excel
    ruta_generada = exportar_reporte_excel(
        ruta_salida=archivo_salida,
        mes=10,
        anio=2026,
        empleados=empleados,
        jornadas_por_empleado=jornadas_map,
    )

    assert ruta_generada.exists()
    assert ruta_generada.stat().st_size > 0

    # 4. Inspeccionar el libro con OpenPyXL
    wb = openpyxl.load_workbook(ruta_generada)
    assert wb.sheetnames == ["Matriz Mensual", "Detalle de Incidencias"]

    # 5. Validar Hoja 1 ("Matriz Mensual")
    ws_matriz = wb["Matriz Mensual"]
    encabezados_matriz = [cell.value for cell in ws_matriz[1] if cell.value is not None]

    # Columnas fijas iniciales
    assert encabezados_matriz[0] == "N°"
    assert encabezados_matriz[1] == "Cédula / ID"
    assert encabezados_matriz[2] == "Nombre y Apellidos"

    # Días del mes (31 días en Octubre)
    dias_esperados = [f"{d:02d}" for d in range(1, 32)]
    assert encabezados_matriz[3:34] == dias_esperados

    # Columnas finales de resumen
    resumen_esperado = [
        "Total Horas",
        "Días Asistidos",
        "Retardos",
        "Faltas Justificadas",
        "Faltas Injustificadas",
        "Total Horas Retraso",
        "Total Horas Extras",
    ]
    assert encabezados_matriz[34:] == resumen_esperado

    # Validar fila de Carlos Pérez (Fila 2)
    fila_carlos = [cell.value for cell in ws_matriz[2]]
    assert fila_carlos[0] == 1
    assert fila_carlos[1] == 101
    assert fila_carlos[2] == "CARLOS PÉREZ"
    assert fila_carlos[3] == 8.0  # Día 1
    assert fila_carlos[4] == 7.58  # Día 2
    assert fila_carlos[7] == 7.5  # Día 5

    # Totales de Carlos Pérez:
    # Retardo del Día 2 JUSTIFICADO -> NO suma a penalizables ni a horas retraso.
    # Retardo Día 5 PENDIENTE -> suma 1 retardo, 0.33h retraso y 3.00h extras.
    assert fila_carlos[34] == 23.08  # Total Horas
    assert fila_carlos[35] == 3  # Días Asistidos
    assert fila_carlos[36] == 1  # Retardos Penalizables
    assert fila_carlos[37] == 0  # Faltas Justificadas
    assert fila_carlos[38] == 0  # Faltas Injustificadas
    assert fila_carlos[39] == 0.33  # Total Horas Retraso
    assert fila_carlos[40] == 3.0  # Total Horas Extras

    # Validar fila de María Rodríguez (Fila 3)
    fila_maria = [cell.value for cell in ws_matriz[3]]
    assert fila_maria[3] == "FJ"  # Día 1: Inasistencia justificada
    assert fila_maria[4] == "F"  # Día 2: Inasistencia injustificada
    assert fila_maria[7] == "MH"  # Día 5: Marcaje huérfano
    assert fila_maria[34] == 0.0 or fila_maria[34] == 0  # Total Horas
    assert fila_maria[35] == 0  # Días Asistidos
    assert fila_maria[36] == 0  # Retardos Penalizables
    assert fila_maria[37] == 1  # Faltas Justificadas (Día 1)
    assert fila_maria[38] == 2  # Faltas Injustificadas (Día 2 + Día 5)
    assert fila_maria[39] == 0.0  # Total Horas Retraso
    assert fila_maria[40] == 0.0  # Total Horas Extras

    # 6. Validar Hoja 2 ("Detalle de Incidencias")
    ws_detalle = wb["Detalle de Incidencias"]
    encabezados_detalle = [
        cell.value for cell in ws_detalle[1] if cell.value is not None
    ]
    assert encabezados_detalle == [
        "Fecha",
        "Cédula / ID",
        "Nombre y Apellidos",
        "Incidencia",
        "Entrada",
        "Salida",
        "Estado Auditoría",
        "Motivo Sanitizado",
    ]

    # Total de incidencias: Carlos (2) + María (3) + Juan (1) = 6 filas de detalle
    filas_detalle = list(ws_detalle.iter_rows(min_row=2, values_only=True))
    assert len(filas_detalle) == 6

    # Verificar que el retardo justificado de Carlos esté en la hoja 2
    fila_retardo_carlos = next(
        f for f in filas_detalle if f[0] == "2026-10-02" and f[2] == "CARLOS PÉREZ"
    )
    assert fila_retardo_carlos[1] == "101"
    assert fila_retardo_carlos[3] == "RETARDO"
    assert fila_retardo_carlos[4] == "08:25:00"
    assert fila_retardo_carlos[5] == "17:00:00"
    assert fila_retardo_carlos[6] == "Justificado"
    assert fila_retardo_carlos[7] == "Consulta en IVSS avalada"

    # Verificar inasistencia justificada de María
    fila_inasistencia_maria = next(
        f for f in filas_detalle if f[0] == "2026-10-01" and f[2] == "MARÍA RODRÍGUEZ"
    )
    assert fila_inasistencia_maria[3] == "INASISTENCIA"
    assert fila_inasistencia_maria[4] == "--:--"
    assert fila_inasistencia_maria[5] == "--:--"
    assert fila_inasistencia_maria[6] == "Justificado"
    assert fila_inasistencia_maria[7] == "Reposo médico 24h"

    # Verificar formato visual de encabezados (Azul corporativo #1E3A8A)
    celda_encabezado = ws_matriz["A1"]
    assert celda_encabezado.fill.start_color.rgb in (
        "001E3A8A",
        "FF1E3A8A",
        "1E3A8A",
    )
    assert celda_encabezado.font.bold is True


def test_casos_limite_exportacion_y_formateo_auditoria(tmp_path: Path) -> None:
    """Verifica casos de días no laborables explícitos, huérfano justificado, jornada especial y estado obsoleto."""
    emp = Empleado(
        id=99,
        en_no=199,
        nombre_completo="LUIS MORALES",
        cedula="V-99887766",
    )
    jornadas = [
        # 1. Huérfano justificado -> "MHJ"
        JornadaDiaria(
            empleado_id=99,
            fecha=date(2026, 10, 1),
            entrada=time(8, 0),
            salida=None,
            horas_brutas=Decimal("0.00"),
            horas_netas=Decimal("0.00"),
            incidencia_detectada=TipoIncidencia.MARCAJE_HUERFANO,
            estado_auditoria=EstadoAuditoria.JUSTIFICADO,
            motivo_justificacion="Falla técnica de lector biométrico",
        ),
        # 2. No laborable explícito -> "-"
        JornadaDiaria(
            empleado_id=99,
            fecha=date(2026, 10, 4),  # Domingo
            incidencia_detectada=TipoIncidencia.NO_LABORABLE,
        ),
        # 3. Jornada especial sin horas -> 0.0
        JornadaDiaria(
            empleado_id=99,
            fecha=date(2026, 10, 10),
            horas_brutas=Decimal("0.00"),
            horas_netas=Decimal("0.00"),
            incidencia_detectada=TipoIncidencia.JORNADA_ESPECIAL,
            estado_auditoria=EstadoAuditoria.OBSOLETO,
            motivo_justificacion="Reemplazado por marcaje regular",
        ),
    ]

    archivo = tmp_path / "Reporte_Casos_Limite.xlsx"
    exportar_reporte_excel(
        ruta_salida=archivo,
        mes=10,
        anio=2026,
        empleados=[emp],
        jornadas_por_empleado={99: jornadas},
    )

    wb = openpyxl.load_workbook(archivo)
    ws_matriz = wb["Matriz Mensual"]
    ws_detalle = wb["Detalle de Incidencias"]

    # Validar celdas en matriz
    assert ws_matriz.cell(row=2, column=4).value == "MHJ"  # Día 1
    assert ws_matriz.cell(row=2, column=7).value == "-"  # Día 4
    assert ws_matriz.cell(row=2, column=13).value == 0.0  # Día 10

    # Validar estado Obsoleto en detalle
    fila_obsoleto = next(
        f
        for f in ws_detalle.iter_rows(min_row=2, values_only=True)
        if f[3] == "JORNADA_ESPECIAL"
    )
    assert fila_obsoleto[6] == "Obsoleto"
    assert fila_obsoleto[7] == "Reemplazado por marcaje regular"
