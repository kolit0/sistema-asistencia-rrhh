"""Pruebas unitarias para el detector y clasificador de incidencias diarias (T3 / RF-4, RF-10)."""

from datetime import date, datetime, time
from decimal import Decimal

from src.core.detector_incidencias import (
    calcular_resumen_mensual,
    clasificar_incidencia_diaria,
    consolidar_jornada_diaria,
)
from src.core.models import (
    EstadoAuditoria,
    Justificacion,
    MarcajeCrudo,
    ParametrosJornada,
    TipoIncidencia,
)


def test_detectar_incidencia_regular_lunes_a_jueves() -> None:
    """Verifica que una jornada dentro de tolerancia de lunes a jueves sea REGULAR."""
    fecha_lunes = date(2026, 10, 5)
    params = ParametrosJornada()

    # Entrada 08:05 (tolerancia 10 min -> hasta 08:10) y Salida 16:58 (tolerancia 5 min -> desde 16:55)
    incidencia = clasificar_incidencia_diaria(
        fecha=fecha_lunes,
        entrada=time(8, 5),
        salida=time(16, 58),
        total_marcajes=2,
        parametros=params,
    )
    assert incidencia == TipoIncidencia.REGULAR


def test_detectar_incidencia_regular_viernes() -> None:
    """Verifica que una jornada de viernes evalúe la hora oficial de salida (17:00, horario unificado Lu-Vi)."""
    fecha_viernes = date(2026, 10, 9)
    params = ParametrosJornada()

    # Entrada 08:00 y Salida 16:56 (oficial viernes 17:00 - 5 min = 16:55)
    incidencia = clasificar_incidencia_diaria(
        fecha=fecha_viernes,
        entrada=time(8, 0),
        salida=time(16, 56),
        total_marcajes=2,
        parametros=params,
    )
    assert incidencia == TipoIncidencia.REGULAR


def test_detectar_retardo_limites() -> None:
    """Verifica la frontera exacta de retardo (tolerancia de 10 min por defecto)."""
    fecha = date(2026, 10, 6)  # Martes
    params = ParametrosJornada()

    # 08:10:00 exacto es puntual (dentro de tolerancia)
    inc_limite = clasificar_incidencia_diaria(
        fecha=fecha,
        entrada=time(8, 10, 0),
        salida=time(17, 0, 0),
        total_marcajes=2,
        parametros=params,
    )
    assert inc_limite == TipoIncidencia.REGULAR

    # 08:10:01 es retardo (+1 segundo sobre la tolerancia)
    inc_retardo = clasificar_incidencia_diaria(
        fecha=fecha,
        entrada=time(8, 10, 1),
        salida=time(17, 0, 0),
        total_marcajes=2,
        parametros=params,
    )
    assert inc_retardo == TipoIncidencia.RETARDO


def test_detectar_salida_anticipada_limites_lunes_a_jueves() -> None:
    """Verifica la frontera de salida anticipada de lunes a jueves (17:00 - 5 min = 16:55)."""
    fecha = date(2026, 10, 7)  # Miércoles
    params = ParametrosJornada()

    # 16:55:00 es puntual
    inc_limite = clasificar_incidencia_diaria(
        fecha=fecha,
        entrada=time(8, 0, 0),
        salida=time(16, 55, 0),
        total_marcajes=2,
        parametros=params,
    )
    assert inc_limite == TipoIncidencia.REGULAR

    # 16:54:59 es salida anticipada
    inc_anticipada = clasificar_incidencia_diaria(
        fecha=fecha,
        entrada=time(8, 0, 0),
        salida=time(16, 54, 59),
        total_marcajes=2,
        parametros=params,
    )
    assert inc_anticipada == TipoIncidencia.SALIDA_ANTICIPADA


def test_detectar_salida_anticipada_viernes() -> None:
    """Verifica salida anticipada en viernes (17:00 - 5 min = 16:55)."""
    fecha_viernes = date(2026, 10, 9)
    params = ParametrosJornada()

    # Salida a las 16:54:30 es salida anticipada (< 16:55)
    inc = clasificar_incidencia_diaria(
        fecha=fecha_viernes,
        entrada=time(8, 0, 0),
        salida=time(16, 54, 30),
        total_marcajes=2,
        parametros=params,
    )
    assert inc == TipoIncidencia.SALIDA_ANTICIPADA

    # Salida a las 16:00:00 (antiguo horario) ahora es salida anticipada
    inc_4pm = clasificar_incidencia_diaria(
        fecha=fecha_viernes,
        entrada=time(8, 0, 0),
        salida=time(16, 0, 0),
        total_marcajes=2,
        parametros=params,
    )
    assert inc_4pm == TipoIncidencia.SALIDA_ANTICIPADA


def test_detectar_retardo_y_salida_anticipada_combinada() -> None:
    """Verifica que ambas anomalías el mismo día generen la etiqueta combinada (RF-4)."""
    fecha = date(2026, 10, 8)  # Jueves
    params = ParametrosJornada()

    inc = clasificar_incidencia_diaria(
        fecha=fecha,
        entrada=time(8, 25, 0),  # Retardo
        salida=time(16, 20, 0),  # Salida anticipada
        total_marcajes=2,
        parametros=params,
    )
    assert inc == TipoIncidencia.RETARDO_Y_SALIDA
    assert inc.value == "RETARDO + SALIDA_ANTICIPADA"


def test_detectar_marcaje_huerfano_dia_laborable() -> None:
    """Verifica que exactamente 1 marcaje en día hábil clasifique como MARCAJE_HUERFANO (RF-4)."""
    fecha = date(2026, 10, 5)
    inc = clasificar_incidencia_diaria(
        fecha=fecha,
        entrada=time(8, 0, 0),
        salida=None,
        total_marcajes=1,
    )
    assert inc == TipoIncidencia.MARCAJE_HUERFANO


def test_detectar_inasistencia_dia_laborable() -> None:
    """Verifica que cero marcajes en día hábil clasifique como INASISTENCIA (RF-4)."""
    fecha = date(2026, 10, 5)
    inc = clasificar_incidencia_diaria(
        fecha=fecha,
        entrada=None,
        salida=None,
        total_marcajes=0,
    )
    assert inc == TipoIncidencia.INASISTENCIA


def test_detectar_fines_de_semana_y_feriados() -> None:
    """Verifica que fines de semana y feriados no sumen inasistencias ni retardos (RF-10)."""
    sabado = date(2026, 10, 10)
    domingo = date(2026, 10, 11)
    feriado = date(2026, 10, 12)  # Feriado en catálogo
    feriados = {feriado}

    # Sin marcajes en no laborables -> NO_LABORABLE
    assert (
        clasificar_incidencia_diaria(sabado, None, None, 0, feriados)
        == TipoIncidencia.NO_LABORABLE
    )
    assert (
        clasificar_incidencia_diaria(domingo, None, None, 0, feriados)
        == TipoIncidencia.NO_LABORABLE
    )
    assert (
        clasificar_incidencia_diaria(feriado, None, None, 0, feriados)
        == TipoIncidencia.NO_LABORABLE
    )

    # Con marcajes en fin de semana o feriado -> JORNADA_ESPECIAL
    assert (
        clasificar_incidencia_diaria(sabado, time(9, 0), time(13, 0), 2, feriados)
        == TipoIncidencia.JORNADA_ESPECIAL
    )
    assert (
        clasificar_incidencia_diaria(domingo, time(8, 0), None, 1, feriados)
        == TipoIncidencia.JORNADA_ESPECIAL
    )
    assert (
        clasificar_incidencia_diaria(feriado, time(8, 0), time(12, 0), 2, feriados)
        == TipoIncidencia.JORNADA_ESPECIAL
    )


def test_consolidar_jornada_diaria_con_rebotes_y_almuerzo() -> None:
    """Verifica el flujo integral de consolidación diaria: anti-rebote + calculadora + detector."""
    fecha = date(2026, 10, 5)
    marcajes = [
        MarcajeCrudo(en_no=1, fecha_hora=datetime(2026, 10, 5, 8, 0, 0)),
        MarcajeCrudo(
            en_no=1, fecha_hora=datetime(2026, 10, 5, 8, 2, 0)
        ),  # Rebote descartado
        MarcajeCrudo(
            en_no=1, fecha_hora=datetime(2026, 10, 5, 12, 30, 0)
        ),  # Intermedio
        MarcajeCrudo(en_no=1, fecha_hora=datetime(2026, 10, 5, 17, 0, 0)),  # Salida
    ]

    jornada = consolidar_jornada_diaria(
        empleado_id=1,
        fecha=fecha,
        marcajes_crudos=marcajes,
    )
    assert jornada.entrada == time(8, 0, 0)
    assert jornada.salida == time(17, 0, 0)
    assert jornada.horas_brutas == Decimal("9.00")
    assert jornada.horas_netas == Decimal("8.00")  # Descuenta 1h almuerzo
    assert jornada.incidencia_detectada == TipoIncidencia.REGULAR
    assert jornada.estado_auditoria is None
    assert len(jornada.marcajes_todos) == 3  # Post anti-rebote


def test_consolidar_jornada_con_justificacion() -> None:
    """Verifica la asignación de estado PENDIENTE si hay incidencia sin amparo, y JUSTIFICADO si tiene registro."""
    fecha = date(2026, 10, 6)
    marcajes_retardo = [
        MarcajeCrudo(en_no=1, fecha_hora=datetime(2026, 10, 6, 8, 30, 0)),
        MarcajeCrudo(en_no=1, fecha_hora=datetime(2026, 10, 6, 17, 0, 0)),
    ]

    # Sin justificación previa -> PENDIENTE
    jornada_pendiente = consolidar_jornada_diaria(
        empleado_id=1,
        fecha=fecha,
        marcajes_crudos=marcajes_retardo,
    )
    assert jornada_pendiente.incidencia_detectada == TipoIncidencia.RETARDO
    assert jornada_pendiente.estado_auditoria == EstadoAuditoria.PENDIENTE
    assert jornada_pendiente.motivo_justificacion is None

    # Con justificación registrada en BD -> JUSTIFICADO
    just = Justificacion(
        empleado_id=1,
        fecha=fecha,
        estado=EstadoAuditoria.JUSTIFICADO,
        motivo="Retraso de transporte público verificado",
    )
    jornada_justificada = consolidar_jornada_diaria(
        empleado_id=1,
        fecha=fecha,
        marcajes_crudos=marcajes_retardo,
        justificacion=just,
    )
    assert jornada_justificada.incidencia_detectada == TipoIncidencia.RETARDO
    assert jornada_justificada.estado_auditoria == EstadoAuditoria.JUSTIFICADO
    assert (
        jornada_justificada.motivo_justificacion
        == "Retraso de transporte público verificado"
    )


def test_consolidar_jornada_obsoleta_cuando_llegan_marcajes_completos() -> None:
    """Verifica que una justificación previa pase a OBSOLETO si reimportación aporta jornada REGULAR (RF-6)."""
    fecha = date(2026, 10, 7)
    marcajes_completos = [
        MarcajeCrudo(en_no=1, fecha_hora=datetime(2026, 10, 7, 8, 0, 0)),
        MarcajeCrudo(en_no=1, fecha_hora=datetime(2026, 10, 7, 17, 0, 0)),
    ]
    just_previa = Justificacion(
        empleado_id=1,
        fecha=fecha,
        estado=EstadoAuditoria.JUSTIFICADO,
        motivo="Marcaje manual previo",
    )

    jornada = consolidar_jornada_diaria(
        empleado_id=1,
        fecha=fecha,
        marcajes_crudos=marcajes_completos,
        justificacion=just_previa,
    )
    assert jornada.incidencia_detectada == TipoIncidencia.REGULAR
    assert jornada.estado_auditoria == EstadoAuditoria.OBSOLETO


def test_kpis_mensuales_retardo_justificado_no_penaliza() -> None:
    """REQUISITO EXPLÍCITO: Un retardo justificado NO debe sumar a Retardos Penalizables."""
    j1 = consolidar_jornada_diaria(
        empleado_id=1,
        fecha=date(2026, 10, 5),  # Lunes: Regular 8 hrs netas
        marcajes_crudos=[
            MarcajeCrudo(en_no=1, fecha_hora=datetime(2026, 10, 5, 8, 0)),
            MarcajeCrudo(en_no=1, fecha_hora=datetime(2026, 10, 5, 17, 0)),
        ],
    )
    j2 = consolidar_jornada_diaria(
        empleado_id=1,
        fecha=date(2026, 10, 6),  # Martes: Retardo JUSTIFICADO
        marcajes_crudos=[
            MarcajeCrudo(en_no=1, fecha_hora=datetime(2026, 10, 6, 8, 25)),
            MarcajeCrudo(en_no=1, fecha_hora=datetime(2026, 10, 6, 17, 0)),
        ],
        justificacion=Justificacion(
            empleado_id=1,
            fecha=date(2026, 10, 6),
            estado=EstadoAuditoria.JUSTIFICADO,
            motivo="Permiso de RRHH",
        ),
    )
    j3 = consolidar_jornada_diaria(
        empleado_id=1,
        fecha=date(2026, 10, 7),  # Miércoles: Retardo PENDIENTE (Injustificado)
        marcajes_crudos=[
            MarcajeCrudo(en_no=1, fecha_hora=datetime(2026, 10, 7, 8, 30)),
            MarcajeCrudo(en_no=1, fecha_hora=datetime(2026, 10, 7, 17, 0)),
        ],
    )

    kpis = calcular_resumen_mensual(empleado_id=1, jornadas=[j1, j2, j3])

    assert kpis.dias_asistidos == 3
    # ¡CLAVE!: j2 fue JUSTIFICADO, por lo que NO penaliza. Solo j3 penaliza.
    assert kpis.retardos_penalizables == 1
    assert kpis.retardos_justificados == 1
    assert kpis.total_retardos == 2
    assert kpis.faltas_injustificadas == 0
    assert kpis.faltas_justificadas == 0


def test_kpis_mensuales_faltas_justificadas_vs_injustificadas() -> None:
    """Verifica que inasistencias y huérfanos se separen según su auditoría."""
    # 1. Inasistencia justificada
    j1 = consolidar_jornada_diaria(
        empleado_id=1,
        fecha=date(2026, 10, 1),
        marcajes_crudos=[],
        justificacion=Justificacion(
            empleado_id=1,
            fecha=date(2026, 10, 1),
            estado=EstadoAuditoria.JUSTIFICADO,
            motivo="Reposo médico avalado",
        ),
    )
    # 2. Inasistencia injustificada
    j2 = consolidar_jornada_diaria(
        empleado_id=1,
        fecha=date(2026, 10, 2),
        marcajes_crudos=[],
        justificacion=Justificacion(
            empleado_id=1,
            fecha=date(2026, 10, 2),
            estado=EstadoAuditoria.INJUSTIFICADO,
            motivo="Sin justificativo",
        ),
    )
    # 3. Marcaje huérfano sin auditar (PENDIENTE)
    j3 = consolidar_jornada_diaria(
        empleado_id=1,
        fecha=date(2026, 10, 5),
        marcajes_crudos=[MarcajeCrudo(en_no=1, fecha_hora=datetime(2026, 10, 5, 8, 0))],
    )
    # 4. Jornada normal asistida
    j4 = consolidar_jornada_diaria(
        empleado_id=1,
        fecha=date(2026, 10, 6),
        marcajes_crudos=[
            MarcajeCrudo(en_no=1, fecha_hora=datetime(2026, 10, 6, 8, 0)),
            MarcajeCrudo(en_no=1, fecha_hora=datetime(2026, 10, 6, 17, 0)),
        ],
    )

    kpis = calcular_resumen_mensual(empleado_id=1, jornadas=[j1, j2, j3, j4])

    assert kpis.dias_asistidos == 1  # Solo j4 asistió efectivamente
    assert kpis.faltas_justificadas == 1  # j1
    assert (
        kpis.faltas_injustificadas == 2
    )  # j2 (injustificada) + j3 (huérfano pendiente)
    assert kpis.total_faltas == 3


def test_kpis_mensuales_salidas_anticipadas_y_doble_anomalia() -> None:
    """Verifica el cálculo de KPIs para salidas anticipadas, retardo+salida y jornada especial."""
    # 1. Salida anticipada JUSTIFICADA
    j1 = consolidar_jornada_diaria(
        empleado_id=1,
        fecha=date(2026, 10, 1),
        marcajes_crudos=[
            MarcajeCrudo(en_no=1, fecha_hora=datetime(2026, 10, 1, 8, 0)),
            MarcajeCrudo(en_no=1, fecha_hora=datetime(2026, 10, 1, 15, 0)),
        ],
        justificacion=Justificacion(
            empleado_id=1,
            fecha=date(2026, 10, 1),
            estado=EstadoAuditoria.JUSTIFICADO,
            motivo="Salida autorizada por emergencia familiar",
        ),
    )
    # 2. Salida anticipada PENDIENTE
    j2 = consolidar_jornada_diaria(
        empleado_id=1,
        fecha=date(2026, 10, 2),
        marcajes_crudos=[
            MarcajeCrudo(en_no=1, fecha_hora=datetime(2026, 10, 2, 8, 0)),
            MarcajeCrudo(en_no=1, fecha_hora=datetime(2026, 10, 2, 14, 0)),
        ],
    )
    # 3. Retardo + Salida Anticipada JUSTIFICADA
    j3 = consolidar_jornada_diaria(
        empleado_id=1,
        fecha=date(2026, 10, 5),
        marcajes_crudos=[
            MarcajeCrudo(en_no=1, fecha_hora=datetime(2026, 10, 5, 8, 30)),
            MarcajeCrudo(en_no=1, fecha_hora=datetime(2026, 10, 5, 15, 0)),
        ],
        justificacion=Justificacion(
            empleado_id=1,
            fecha=date(2026, 10, 5),
            estado=EstadoAuditoria.JUSTIFICADO,
            motivo="Cita médica justificada completa",
        ),
    )
    # 4. Retardo + Salida Anticipada PENDIENTE (Injustificada)
    j4 = consolidar_jornada_diaria(
        empleado_id=1,
        fecha=date(2026, 10, 6),
        marcajes_crudos=[
            MarcajeCrudo(en_no=1, fecha_hora=datetime(2026, 10, 6, 8, 30)),
            MarcajeCrudo(en_no=1, fecha_hora=datetime(2026, 10, 6, 15, 0)),
        ],
    )
    # 5. Jornada especial en sábado con asistencia
    j5 = consolidar_jornada_diaria(
        empleado_id=1,
        fecha=date(2026, 10, 10),  # Sábado
        marcajes_crudos=[
            MarcajeCrudo(en_no=1, fecha_hora=datetime(2026, 10, 10, 8, 0)),
            MarcajeCrudo(en_no=1, fecha_hora=datetime(2026, 10, 10, 12, 0)),
        ],
    )

    kpis = calcular_resumen_mensual(empleado_id=1, jornadas=[j1, j2, j3, j4, j5])

    assert kpis.dias_asistidos == 5
    assert kpis.dias_jornada_especial == 1
    assert kpis.retardos_justificados == 1  # j3
    assert kpis.retardos_penalizables == 1  # j4
    assert kpis.salidas_anticipadas_justificadas == 2  # j1 + j3
    assert kpis.salidas_anticipadas_penalizables == 2  # j2 + j4
    assert kpis.total_incidencias == 5
    assert kpis.total_retardos == 2
    assert kpis.total_faltas == 0


def test_entrada_temprana_con_jornada_completa_no_marca_salida_anticipada() -> None:
    """Verifica el caso de empleados que entran temprano y completan la jornada (ej. 7.99h).

    Si el empleado entró a las 07:49:20 y salió a las 16:48:43 (horas netas 7.99h con 1h almuerzo),
    al haber completado la jornada completa sin retardo, se clasifica como REGULAR.
    """
    fecha = date(2026, 11, 3)  # Martes
    marcajes = [
        MarcajeCrudo(en_no=30987970, fecha_hora=datetime(2026, 11, 3, 7, 49, 20)),
        MarcajeCrudo(en_no=30987970, fecha_hora=datetime(2026, 11, 3, 16, 48, 43)),
    ]
    jornada = consolidar_jornada_diaria(
        empleado_id=1,
        fecha=fecha,
        marcajes_crudos=marcajes,
    )
    assert jornada.horas_netas is not None
    assert jornada.horas_netas == Decimal("7.99")
    assert jornada.incidencia_detectada == TipoIncidencia.REGULAR
    assert jornada.estado_auditoria is None


def test_dias_futuros_no_transcurridos_no_marcan_injustificado_y_resumen_hasta_hoy() -> (
    None
):
    """Verifica que los días hábiles futuros sin marcajes no se marquen como inasistencia injustificada."""
    corte = date(2026, 11, 9)  # Lunes 9 de noviembre

    # 1. Día pasado (5 nov) sin marcaje -> INASISTENCIA (Falta)
    j_pasada = consolidar_jornada_diaria(
        empleado_id=1,
        fecha=date(2026, 11, 5),
        marcajes_crudos=[],
        fecha_corte=corte,
    )
    assert j_pasada.incidencia_detectada == TipoIncidencia.INASISTENCIA
    assert j_pasada.estado_auditoria == EstadoAuditoria.PENDIENTE

    # 2. Día futuro (12 nov) sin marcaje ni justificación -> NO_LABORABLE (pendiente futura)
    j_futura_vacia = consolidar_jornada_diaria(
        empleado_id=1,
        fecha=date(2026, 11, 12),
        marcajes_crudos=[],
        fecha_corte=corte,
    )
    assert j_futura_vacia.incidencia_detectada == TipoIncidencia.NO_LABORABLE
    assert j_futura_vacia.estado_auditoria is None

    # 3. Día futuro (13 nov) con justificación previa -> INASISTENCIA con JUSTIFICADO (FJ)
    j_futura_just = consolidar_jornada_diaria(
        empleado_id=1,
        fecha=date(2026, 11, 13),
        marcajes_crudos=[],
        justificacion=Justificacion(
            id=1,
            empleado_id=1,
            fecha=date(2026, 11, 13),
            estado=EstadoAuditoria.JUSTIFICADO,
            motivo="Cita médica programada",
        ),
        fecha_corte=corte,
    )
    assert j_futura_just.incidencia_detectada == TipoIncidencia.INASISTENCIA
    assert j_futura_just.estado_auditoria == EstadoAuditoria.JUSTIFICADO

    # 4. Cálculo de resumen mensual: las faltas injustificadas solo deben ser 1 (la del 5 nov), NO la del 12
    kpis = calcular_resumen_mensual(
        empleado_id=1,
        jornadas=[j_pasada, j_futura_vacia, j_futura_just],
        fecha_corte=corte,
    )
    assert kpis.faltas_injustificadas == 1  # Solo la jornada transcurrida
    assert kpis.faltas_justificadas == 1  # La justificada del 13


def test_kpis_mensuales_acumulado_horas_retraso_y_horas_extras() -> None:
    """Verifica acumulación exacta sin deriva de redondeo de horas de retraso (desde 8:10) y horas extras (tras 17:00)."""
    # Día 1: Retardo 10 min (08:20) y salida 20:00 (3h extras) - PENDIENTE
    j1 = consolidar_jornada_diaria(
        empleado_id=1,
        fecha=date(2026, 11, 2),
        marcajes_crudos=[
            MarcajeCrudo(en_no=1, fecha_hora=datetime(2026, 11, 2, 8, 20)),
            MarcajeCrudo(en_no=1, fecha_hora=datetime(2026, 11, 2, 20, 0)),
        ],
    )
    # Día 2: Retardo 10 min (08:20) y salida 17:30 (30m extras) - PENDIENTE
    j2 = consolidar_jornada_diaria(
        empleado_id=1,
        fecha=date(2026, 11, 3),
        marcajes_crudos=[
            MarcajeCrudo(en_no=1, fecha_hora=datetime(2026, 11, 3, 8, 20)),
            MarcajeCrudo(en_no=1, fecha_hora=datetime(2026, 11, 3, 17, 30)),
        ],
    )
    # Día 3: Retardo 40 min (08:50) pero JUSTIFICADO -> NO suma al tiempo de retraso penalizable, pero sí suma 1h extra (18:00)
    j3 = consolidar_jornada_diaria(
        empleado_id=1,
        fecha=date(2026, 11, 4),
        marcajes_crudos=[
            MarcajeCrudo(en_no=1, fecha_hora=datetime(2026, 11, 4, 8, 50)),
            MarcajeCrudo(en_no=1, fecha_hora=datetime(2026, 11, 4, 18, 0)),
        ],
        justificacion=Justificacion(
            empleado_id=1,
            fecha=date(2026, 11, 4),
            estado=EstadoAuditoria.JUSTIFICADO,
            motivo="Permiso médico matutino",
        ),
    )
    # Día 4: Retardo 10 min (08:20) y salida puntual 17:00 - PENDIENTE
    # Acumulado de 3 retardos de 10 min exactos = 30 min exactos (0.50h, sin deriva por redondeo)
    j4 = consolidar_jornada_diaria(
        empleado_id=1,
        fecha=date(2026, 11, 5),
        marcajes_crudos=[
            MarcajeCrudo(en_no=1, fecha_hora=datetime(2026, 11, 5, 8, 20)),
            MarcajeCrudo(en_no=1, fecha_hora=datetime(2026, 11, 5, 17, 0)),
        ],
    )

    assert j1.segundos_retraso == 600
    assert j1.segundos_extras == 10800
    assert j1.horas_extras == Decimal("3.00")

    kpis = calcular_resumen_mensual(empleado_id=1, jornadas=[j1, j2, j3, j4])
    assert kpis.retardos_penalizables == 3
    assert kpis.retardos_justificados == 1
    assert kpis.total_segundos_retraso == 1800  # 30 minutos exactos
    assert kpis.total_horas_retraso == Decimal("0.50")
    assert kpis.total_segundos_extras == 16200  # 3h + 0.5h + 1h = 4h30m
    assert kpis.total_horas_extras == Decimal("4.50")
