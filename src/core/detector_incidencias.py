"""Módulo de detección, clasificación y consolidación de incidencias diarias (RF-4, RF-10)."""

from collections.abc import Collection
from datetime import date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal

from src.core.antirebote import filtrar_rebotes
from src.core.calculadora import (
    calcular_horas_jornada,
    calcular_tiempo_retraso_y_extras,
)
from src.core.models import (
    EstadoAuditoria,
    JornadaDiaria,
    Justificacion,
    MarcajeCrudo,
    ParametrosJornada,
    ResumenMensualEmpleado,
    TipoIncidencia,
)


def _sumar_minutos(t: time, minutos: int) -> time:
    """Suma minutos a un objeto time."""
    dt = datetime.combine(date.min, t) + timedelta(minutes=minutos)
    return dt.time()


def _restar_minutos(t: time, minutos: int) -> time:
    """Resta minutos a un objeto time."""
    dt = datetime.combine(date.min, t) - timedelta(minutes=minutos)
    return dt.time()


def clasificar_incidencia_diaria(
    fecha: date,
    entrada: time | None,
    salida: time | None,
    total_marcajes: int,
    feriados: Collection[date] | None = None,
    parametros: ParametrosJornada | None = None,
    horas_netas: Decimal | None = None,
    fecha_corte: date | None = None,
    tiene_justificacion: bool = False,
) -> TipoIncidencia:
    """Determina la clasificación de incidencia para una jornada de calendario.

    Reglas (RF-4, RF-10):
    1. Si es fin de semana (sábado/domingo) o día feriado:
       - 0 marcajes -> NO_LABORABLE
       - >= 1 marcaje -> JORNADA_ESPECIAL
    2. Si es día laborable (lunes a viernes no feriado):
       - 0 marcajes:
         * Si la fecha es futura (> fecha_corte) y no tiene justificación previa -> NO_LABORABLE (pendiente)
         * En caso contrario -> INASISTENCIA
       - 1 marcaje -> MARCAJE_HUERFANO
       - >= 2 marcajes:
         * Entrada > hora_entrada + tolerancia_entrada -> RETARDO
         * Salida < hora_salida (Lu-Vi 17:00) - tolerancia_salida -> SALIDA_ANTICIPADA
         * Exención de salida anticipada: Si el empleado no llegó tarde (sin retardo) y
           cumplió las horas netas de la jornada completa (ej. entró más temprano y completó
           el tiempo de trabajo neto exigido), se considera REGULAR.
         * Si coinciden ambas -> RETARDO + SALIDA_ANTICIPADA
         * En caso contrario -> REGULAR
    """
    params = parametros or ParametrosJornada()
    dias_feriados = set(feriados or [])
    corte = fecha_corte if fecha_corte is not None else date.today()

    es_fin_de_semana = fecha.weekday() in (5, 6)
    es_feriado = fecha in dias_feriados

    if es_fin_de_semana or es_feriado:
        if total_marcajes == 0:
            return TipoIncidencia.NO_LABORABLE
        return TipoIncidencia.JORNADA_ESPECIAL

    # Día hábil de lunes a viernes
    if total_marcajes == 0:
        if fecha > corte and not tiene_justificacion:
            return TipoIncidencia.NO_LABORABLE
        return TipoIncidencia.INASISTENCIA

    if total_marcajes == 1:
        return TipoIncidencia.MARCAJE_HUERFANO

    # 2 o más marcajes válidos
    es_retardo = False
    es_salida_anticipada = False

    if entrada is not None:
        limite_entrada = _sumar_minutos(
            params.hora_entrada, params.tolerancia_entrada_min
        )
        if entrada > limite_entrada:
            es_retardo = True

    if salida is not None:
        # Determinar horario oficial de salida según el día de la semana
        hora_oficial_salida = (
            params.hora_salida_viernes
            if fecha.weekday() == 4
            else params.hora_salida_lunes_jueves
        )
        limite_salida = _restar_minutos(
            hora_oficial_salida, params.tolerancia_salida_min
        )
        if salida < limite_salida:
            es_salida_anticipada = True

    # Regla de Jornada Completa por Entrada Temprana:
    # Si el empleado no incurrió en retardo y completó las horas netas de la jornada completa esperada
    # (por ejemplo, entró antes del horario oficial y totalizó >= 7.95h netas sobre 8.00h esperadas),
    # se considera jornada regular cumplida y se exime de salida anticipada.
    if es_salida_anticipada and not es_retardo and horas_netas is not None:
        hora_oficial_salida = (
            params.hora_salida_viernes
            if fecha.weekday() == 4
            else params.hora_salida_lunes_jueves
        )
        dt_oficial_in = datetime.combine(fecha, params.hora_entrada)
        dt_oficial_out = datetime.combine(fecha, hora_oficial_salida)
        if dt_oficial_out > dt_oficial_in:
            seg_oficiales = (dt_oficial_out - dt_oficial_in).total_seconds()
            horas_brutas_esperadas = Decimal(seg_oficiales) / Decimal(3600)
            if horas_brutas_esperadas >= params.umbral_almuerzo_horas:
                horas_netas_esperadas = horas_brutas_esperadas - (
                    Decimal(params.descuento_almuerzo_min) / Decimal(60)
                )
            else:
                horas_netas_esperadas = horas_brutas_esperadas

            # Margen de tolerancia de redondeo/segundos (0.05h = 3 minutos)
            if horas_netas >= (horas_netas_esperadas - Decimal("0.05")):
                es_salida_anticipada = False

    if es_retardo and es_salida_anticipada:
        return TipoIncidencia.RETARDO_Y_SALIDA
    if es_retardo:
        return TipoIncidencia.RETARDO
    if es_salida_anticipada:
        return TipoIncidencia.SALIDA_ANTICIPADA

    return TipoIncidencia.REGULAR


def consolidar_jornada_diaria(
    empleado_id: int,
    fecha: date,
    marcajes_crudos: list[MarcajeCrudo],
    justificacion: Justificacion | None = None,
    feriados: Collection[date] | None = None,
    parametros: ParametrosJornada | None = None,
    fecha_corte: date | None = None,
) -> JornadaDiaria:
    """Consolida la jornada de un empleado en una fecha combinando biometría y justificaciones (RF-3, RF-4, RF-5, RF-6)."""
    params = parametros or ParametrosJornada()

    # 1. Filtro anti-rebote (<= 5 min)
    marcajes_validos = filtrar_rebotes(marcajes_crudos, ventana_minutos=5)

    # 2. Regla de extremos y deducción de almuerzo
    entrada, salida, horas_brutas, horas_netas = calcular_horas_jornada(
        marcajes_validos, params
    )

    # 3. Detección y clasificación de anomalías
    dias_feriados = set(feriados or [])
    es_dia_no_laborable = fecha.weekday() in (5, 6) or fecha in dias_feriados

    incidencia = clasificar_incidencia_diaria(
        fecha=fecha,
        entrada=entrada,
        salida=salida,
        total_marcajes=len(marcajes_validos),
        feriados=dias_feriados,
        parametros=params,
        horas_netas=horas_netas,
        fecha_corte=fecha_corte,
        tiene_justificacion=justificacion is not None,
    )

    # 3.5 Cálculo exacto de retraso (desde límite entrada, ej. 08:10) y horas extras (tras salida, ej. 17:00)
    (
        segundos_retraso,
        horas_retraso,
        segundos_extras,
        horas_extras,
    ) = calcular_tiempo_retraso_y_extras(
        fecha=fecha,
        entrada=entrada,
        salida=salida,
        total_marcajes=len(marcajes_validos),
        es_dia_no_laborable=es_dia_no_laborable,
        parametros=params,
    )

    # 4. Estado de auditoría y justificaciones
    estado_auditoria: EstadoAuditoria | None = None
    motivo_justificacion: str | None = None

    anomalias_auditables = {
        TipoIncidencia.RETARDO,
        TipoIncidencia.SALIDA_ANTICIPADA,
        TipoIncidencia.RETARDO_Y_SALIDA,
        TipoIncidencia.MARCAJE_HUERFANO,
        TipoIncidencia.INASISTENCIA,
    }

    if justificacion is not None:
        motivo_justificacion = justificacion.motivo
        if incidencia == TipoIncidencia.REGULAR:
            # Si la jornada ahora es regular gracias a nuevos marcajes, la justificación previa queda OBSOLETA (RF-6)
            estado_auditoria = EstadoAuditoria.OBSOLETO
        else:
            estado_auditoria = justificacion.estado
    elif incidencia in anomalias_auditables:
        estado_auditoria = EstadoAuditoria.PENDIENTE

    todos_los_marcajes = [m.fecha_hora.time() for m in marcajes_validos]

    return JornadaDiaria(
        empleado_id=empleado_id,
        fecha=fecha,
        entrada=entrada,
        salida=salida,
        horas_brutas=horas_brutas,
        horas_netas=horas_netas,
        incidencia_detectada=incidencia,
        estado_auditoria=estado_auditoria,
        motivo_justificacion=motivo_justificacion,
        marcajes_todos=todos_los_marcajes,
        horas_retraso=horas_retraso,
        horas_extras=horas_extras,
        segundos_retraso=segundos_retraso,
        segundos_extras=segundos_extras,
    )


def _segundos_desde_jornada(segundos: int, horas: Decimal) -> int:
    """Obtiene los segundos exactos priorizando el valor entero y respaldando con Decimal."""
    if segundos > 0:
        return segundos
    if horas > Decimal("0.00"):
        return int((horas * Decimal(3600)).to_integral_value(rounding=ROUND_HALF_UP))
    return 0


def calcular_resumen_mensual(
    empleado_id: int,
    jornadas: list[JornadaDiaria],
    fecha_corte: date | None = None,
) -> ResumenMensualEmpleado:
    """Calcula el consolidado mensual de KPIs de asistencia para nómina.

    Reglas de Cómputo (Plan 3 / RF-6 / RF-7):
    - total_horas_trabajadas: suma de horas_netas reales.
    - dias_asistidos: +1 por cada jornada donde hubo asistencia efectiva (horas_netas > 0).
    - retardos_penalizables: jornadas con RETARDO o RETARDO+SALIDA cuyo estado sea PENDIENTE o INJUSTIFICADO.
      (UN RETARDO JUSTIFICADO NO SUMA A RETARDOS PENALIZABLES NI A HORAS DE RETRASO).
    - retardos_justificados: jornadas con RETARDO o RETARDO+SALIDA con estado JUSTIFICADO.
    - total_horas_retraso: suma exacta del tiempo de retraso (desde 08:10) de retardos no justificados.
    - total_horas_extras: suma exacta del tiempo trabajado posterior a la hora oficial de salida (17:00).
    - faltas_injustificadas: jornadas con INASISTENCIA o MARCAJE_HUERFANO ocurridas hasta la fecha de corte (día actual) con estado PENDIENTE o INJUSTIFICADO.
    - faltas_justificadas: jornadas con INASISTENCIA o MARCAJE_HUERFANO con estado JUSTIFICADO (exoneradas).
    - salidas_anticipadas_penalizables: jornadas con SALIDA_ANTICIPADA o RETARDO+SALIDA con estado PENDIENTE o INJUSTIFICADO.
    - salidas_anticipadas_justificadas: jornadas con SALIDA_ANTICIPADA o RETARDO+SALIDA con estado JUSTIFICADO.
    """
    total_horas = Decimal("0.00")
    dias_asistidos = 0
    retardos_pen = 0
    retardos_just = 0
    salidas_pen = 0
    salidas_just = 0
    faltas_inj = 0
    faltas_just = 0
    dias_especial = 0
    total_incidencias = 0
    total_seg_retraso = 0
    total_seg_extras = 0
    corte = fecha_corte if fecha_corte is not None else date.today()

    for j in jornadas:
        total_horas += j.horas_netas
        total_seg_extras += _segundos_desde_jornada(j.segundos_extras, j.horas_extras)

        if j.horas_netas > Decimal("0.00"):
            dias_asistidos += 1

        if j.incidencia_detectada == TipoIncidencia.JORNADA_ESPECIAL:
            dias_especial += 1
            total_incidencias += 1

        elif j.incidencia_detectada in (
            TipoIncidencia.INASISTENCIA,
            TipoIncidencia.MARCAJE_HUERFANO,
        ):
            # Solo se computan como faltas injustificadas las jornadas transcurridas hasta el día de corte
            if j.fecha <= corte or j.estado_auditoria == EstadoAuditoria.JUSTIFICADO:
                total_incidencias += 1
                if j.estado_auditoria == EstadoAuditoria.JUSTIFICADO:
                    faltas_just += 1
                else:
                    faltas_inj += 1

        elif j.incidencia_detectada in (
            TipoIncidencia.RETARDO,
            TipoIncidencia.RETARDO_Y_SALIDA,
        ):
            total_incidencias += 1
            if j.estado_auditoria == EstadoAuditoria.JUSTIFICADO:
                retardos_just += 1
            else:
                retardos_pen += 1
                total_seg_retraso += _segundos_desde_jornada(
                    j.segundos_retraso, j.horas_retraso
                )

            if j.incidencia_detectada == TipoIncidencia.RETARDO_Y_SALIDA:
                if j.estado_auditoria == EstadoAuditoria.JUSTIFICADO:
                    salidas_just += 1
                else:
                    salidas_pen += 1

        elif j.incidencia_detectada == TipoIncidencia.SALIDA_ANTICIPADA:
            total_incidencias += 1
            if j.estado_auditoria == EstadoAuditoria.JUSTIFICADO:
                salidas_just += 1
            else:
                salidas_pen += 1

    total_horas_retraso = (Decimal(total_seg_retraso) / Decimal(3600)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    total_horas_extras = (Decimal(total_seg_extras) / Decimal(3600)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )

    return ResumenMensualEmpleado(
        empleado_id=empleado_id,
        total_horas_trabajadas=total_horas,
        dias_asistidos=dias_asistidos,
        retardos_penalizables=retardos_pen,
        retardos_justificados=retardos_just,
        salidas_anticipadas_penalizables=salidas_pen,
        salidas_anticipadas_justificadas=salidas_just,
        faltas_injustificadas=faltas_inj,
        faltas_justificadas=faltas_just,
        dias_jornada_especial=dias_especial,
        total_incidencias=total_incidencias,
        total_horas_retraso=total_horas_retraso,
        total_horas_extras=total_horas_extras,
        total_segundos_retraso=total_seg_retraso,
        total_segundos_extras=total_seg_extras,
    )
