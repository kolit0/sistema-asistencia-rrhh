"""Servicio de exportación de reportes de asistencia en formato Excel especializado (RF-7)."""

import calendar
from collections.abc import Collection
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from src.core.detector_incidencias import calcular_resumen_mensual
from src.core.models import (
    Empleado,
    EstadoAuditoria,
    JornadaDiaria,
    ResumenMensualEmpleado,
    TipoIncidencia,
)

# Estilos corporativos según AGENTS.md (#1E3A8A)
COLOR_AZUL_CORPORATIVO = "FF1E3A8A"
COLOR_AZUL_RESUMEN = "FF2563EB"
COLOR_TEXTO_BLANCO = "FFFFFFFF"
COLOR_BORDE_GRIS = "FFE2E8F0"
COLOR_RETRASO_FONDO = "FFFEF2F2"
COLOR_RETRASO_TEXTO = "FF991B1B"
COLOR_EXTRAS_FONDO = "FFECFDF5"
COLOR_EXTRAS_TEXTO = "FF065F46"


def sanitizar_motivo_excel(motivo: str | None) -> str:
    """Sanitiza el motivo de justificación eliminando saltos de línea y tabulaciones para celdas de Excel."""
    if not motivo or not motivo.strip():
        return "Sin justificativo"
    return " ".join(motivo.split())


def _formatear_estado_auditoria(estado: EstadoAuditoria | None) -> str:
    """Convierte el enum de EstadoAuditoria a texto amigable para el reporte."""
    if estado == EstadoAuditoria.JUSTIFICADO:
        return "Justificado"
    if estado == EstadoAuditoria.INJUSTIFICADO:
        return "Injustificado"
    if estado == EstadoAuditoria.OBSOLETO:
        return "Obsoleto"
    return "Pendiente"


def generar_libro_excel(
    mes: int,
    anio: int,
    empleados: Collection[Empleado],
    jornadas_por_empleado: dict[int, list[JornadaDiaria]],
    resumenes_por_empleado: dict[int, ResumenMensualEmpleado] | None = None,
) -> openpyxl.Workbook:
    """Genera un Workbook de OpenPyXL con las dos hojas especificadas en RF-7:

    1. 'Matriz Mensual': Empleados vs días del mes con horas netas y columnas de resumen de nómina.
    2. 'Detalle de Incidencias': Reporte tabular de todas las anomalías con su motivo auditado.
    """
    wb = openpyxl.Workbook()
    num_dias = calendar.monthrange(anio, mes)[1]

    # Estilos comunes
    fuente_cuerpo = Font(name="Segoe UI", size=10)
    fuente_encabezado = Font(
        name="Segoe UI", size=10, bold=True, color=COLOR_TEXTO_BLANCO
    )
    fill_encabezado_principal = PatternFill(
        start_color=COLOR_AZUL_CORPORATIVO,
        end_color=COLOR_AZUL_CORPORATIVO,
        fill_type="solid",
    )
    fill_encabezado_resumen = PatternFill(
        start_color=COLOR_AZUL_RESUMEN,
        end_color=COLOR_AZUL_RESUMEN,
        fill_type="solid",
    )
    fill_retraso = PatternFill(
        start_color=COLOR_RETRASO_FONDO,
        end_color=COLOR_RETRASO_FONDO,
        fill_type="solid",
    )
    fill_extras = PatternFill(
        start_color=COLOR_EXTRAS_FONDO,
        end_color=COLOR_EXTRAS_FONDO,
        fill_type="solid",
    )
    fuente_retraso = Font(
        name="Segoe UI", size=10, bold=True, color=COLOR_RETRASO_TEXTO
    )
    fuente_extras = Font(name="Segoe UI", size=10, bold=True, color=COLOR_EXTRAS_TEXTO)

    borde_fino = Side(border_style="thin", color=COLOR_BORDE_GRIS)
    borde_celda = Border(
        top=borde_fino, left=borde_fino, right=borde_fino, bottom=borde_fino
    )

    alineacion_centro = Alignment(
        horizontal="center", vertical="center", wrap_text=False
    )
    alineacion_izquierda = Alignment(
        horizontal="left", vertical="center", wrap_text=False
    )
    alineacion_derecha = Alignment(
        horizontal="right", vertical="center", wrap_text=False
    )

    # =========================================================================
    # HOJA 1: MATRIZ MENSUAL
    # =========================================================================
    ws_matriz = wb.active
    ws_matriz.title = "Matriz Mensual"
    ws_matriz.views.sheetView[0].showGridLines = True

    encabezados_base = ["N°", "Cédula / ID", "Nombre y Apellidos"]
    encabezados_dias = [f"{d:02d}" for d in range(1, num_dias + 1)]
    encabezados_resumen = [
        "Total Horas",
        "Días Asistidos",
        "Retardos",
        "Faltas Justificadas",
        "Faltas Injustificadas",
        "Total Horas Retraso",
        "Total Horas Extras",
    ]
    todos_encabezados_matriz = encabezados_base + encabezados_dias + encabezados_resumen

    ws_matriz.append(todos_encabezados_matriz)

    # Estilo a fila de encabezados de Matriz Mensual
    col_inicio_resumen = len(encabezados_base) + len(encabezados_dias) + 1
    for col_idx in range(1, len(todos_encabezados_matriz) + 1):
        cell = ws_matriz.cell(row=1, column=col_idx)
        cell.font = fuente_encabezado
        cell.border = borde_celda
        cell.alignment = alineacion_centro
        if col_idx >= col_inicio_resumen:
            cell.fill = fill_encabezado_resumen
        else:
            cell.fill = fill_encabezado_principal

    # Filas de Empleados
    resumenes = resumenes_por_empleado or {}

    for idx, emp in enumerate(empleados, start=1):
        jornadas_emp = jornadas_por_empleado.get(emp.id, [])
        jornadas_map = {j.fecha.day: j for j in jornadas_emp}

        resumen = resumenes.get(emp.id) or calcular_resumen_mensual(
            emp.id, jornadas_emp
        )

        fila: list[object] = [
            idx,
            emp.en_no,
            emp.nombre_completo,
        ]

        # Celdas diarias
        for dia in range(1, num_dias + 1):
            if dia in jornadas_map:
                j = jornadas_map[dia]
                if j.horas_netas > 0:
                    fila.append(float(j.horas_netas))
                elif j.incidencia_detectada == TipoIncidencia.INASISTENCIA:
                    fila.append(
                        "FJ"
                        if j.estado_auditoria == EstadoAuditoria.JUSTIFICADO
                        else "F"
                    )
                elif j.incidencia_detectada == TipoIncidencia.MARCAJE_HUERFANO:
                    fila.append(
                        "MHJ"
                        if j.estado_auditoria == EstadoAuditoria.JUSTIFICADO
                        else "MH"
                    )
                elif j.incidencia_detectada == TipoIncidencia.NO_LABORABLE:
                    fila.append("-")
                else:
                    fila.append(float(j.horas_netas))
            else:
                fila.append("-")

        # Columnas de resumen de nómina
        fila.extend(
            [
                float(resumen.total_horas_trabajadas),
                resumen.dias_asistidos,
                resumen.retardos_penalizables,
                resumen.faltas_justificadas,
                resumen.faltas_injustificadas,
                float(resumen.total_horas_retraso),
                float(resumen.total_horas_extras),
            ]
        )

        ws_matriz.append(fila)
        fila_idx = idx + 1

        # Aplicar bordes, fuentes y alineación a la fila de datos
        col_retraso = col_inicio_resumen + 5
        col_extras = col_inicio_resumen + 6
        for col_idx in range(1, len(todos_encabezados_matriz) + 1):
            c = ws_matriz.cell(row=fila_idx, column=col_idx)
            c.font = fuente_cuerpo
            c.border = borde_celda

            if col_idx == 3:
                c.alignment = alineacion_izquierda
            elif col_idx in (1, 2):
                c.alignment = alineacion_centro
            elif col_idx < col_inicio_resumen:
                c.alignment = alineacion_centro
                if isinstance(c.value, (int, float)):
                    c.number_format = "0.00"
            else:
                c.alignment = alineacion_derecha
                if col_idx in (
                    col_inicio_resumen,
                    col_retraso,
                    col_extras,
                ):  # Columnas de tiempo en horas
                    c.number_format = "0.00"
                if (
                    col_idx == col_retraso
                    and isinstance(c.value, (int, float))
                    and c.value > 0
                ):
                    c.fill = fill_retraso
                    c.font = fuente_retraso
                elif (
                    col_idx == col_extras
                    and isinstance(c.value, (int, float))
                    and c.value > 0
                ):
                    c.fill = fill_extras
                    c.font = fuente_extras

    # =========================================================================
    # HOJA 2: DETALLE DE INCIDENCIAS
    # =========================================================================
    ws_detalle = wb.create_sheet(title="Detalle de Incidencias")
    ws_detalle.views.sheetView[0].showGridLines = True

    encabezados_detalle = [
        "Fecha",
        "Cédula / ID",
        "Nombre y Apellidos",
        "Incidencia",
        "Entrada",
        "Salida",
        "Estado Auditoría",
        "Motivo Sanitizado",
    ]
    ws_detalle.append(encabezados_detalle)

    for col_idx in range(1, len(encabezados_detalle) + 1):
        cell = ws_detalle.cell(row=1, column=col_idx)
        cell.font = fuente_encabezado
        cell.fill = fill_encabezado_principal
        cell.border = borde_celda
        cell.alignment = alineacion_centro

    anomalias_excluidas = {
        TipoIncidencia.REGULAR,
        TipoIncidencia.NO_LABORABLE,
    }

    fila_detalle_idx = 2
    for emp in empleados:
        jornadas_emp = jornadas_por_empleado.get(emp.id, [])
        for j in sorted(jornadas_emp, key=lambda x: x.fecha):
            if j.incidencia_detectada not in anomalias_excluidas:
                fecha_str = j.fecha.strftime("%Y-%m-%d")
                cedula_str = str(emp.en_no)
                nombre_str = emp.nombre_completo
                incidencia_str = j.incidencia_detectada.value
                entrada_str = j.entrada.strftime("%H:%M:%S") if j.entrada else "--:--"
                salida_str = j.salida.strftime("%H:%M:%S") if j.salida else "--:--"
                estado_str = _formatear_estado_auditoria(j.estado_auditoria)
                motivo_str = sanitizar_motivo_excel(j.motivo_justificacion)

                fila_det = [
                    fecha_str,
                    cedula_str,
                    nombre_str,
                    incidencia_str,
                    entrada_str,
                    salida_str,
                    estado_str,
                    motivo_str,
                ]
                ws_detalle.append(fila_det)

                for col_idx in range(1, len(encabezados_detalle) + 1):
                    c = ws_detalle.cell(row=fila_detalle_idx, column=col_idx)
                    c.font = fuente_cuerpo
                    c.border = borde_celda
                    if col_idx in (1, 2, 5, 6, 7):
                        c.alignment = alineacion_centro
                    else:
                        c.alignment = alineacion_izquierda

                fila_detalle_idx += 1

    # =========================================================================
    # AUTO-AJUSTE DE ANCHOS DE COLUMNAS
    # =========================================================================
    for ws in (ws_matriz, ws_detalle):
        for col in ws.columns:
            max_len = 0
            for cell in col:
                val = str(cell.value or "")
                max_len = max(max_len, len(val))
            col_letter = get_column_letter(col[0].column)
            ws.column_dimensions[col_letter].width = max(max_len + 3, 5)

    return wb


def exportar_reporte_excel(
    ruta_salida: str | Path,
    mes: int,
    anio: int,
    empleados: Collection[Empleado],
    jornadas_por_empleado: dict[int, list[JornadaDiaria]],
    resumenes_por_empleado: dict[int, ResumenMensualEmpleado] | None = None,
) -> Path:
    """Genera y guarda en disco el archivo de reporte en Excel con las 2 hojas especializadas."""
    wb = generar_libro_excel(
        mes=mes,
        anio=anio,
        empleados=empleados,
        jornadas_por_empleado=jornadas_por_empleado,
        resumenes_por_empleado=resumenes_por_empleado,
    )
    path_salida = Path(ruta_salida)
    path_salida.parent.mkdir(parents=True, exist_ok=True)
    wb.save(str(path_salida))
    return path_salida
