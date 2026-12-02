"""Modelos y entidades de dominio inmutables para el control de asistencia."""

from dataclasses import dataclass, field
from datetime import date, datetime, time
from decimal import Decimal
from enum import Enum


class CondicionEmpleado(str, Enum):
    """Condición laboral del trabajador en nómina."""

    FIJO = "Fijo"
    EVENTUAL = "Eventual"


class TipoIncidencia(str, Enum):
    """Clasificación técnica de anomalías detectadas en una jornada."""

    REGULAR = "REGULAR"
    RETARDO = "RETARDO"
    SALIDA_ANTICIPADA = "SALIDA_ANTICIPADA"
    RETARDO_Y_SALIDA = "RETARDO + SALIDA_ANTICIPADA"
    MARCAJE_HUERFANO = "MARCAJE_HUERFANO"
    INASISTENCIA = "INASISTENCIA"
    JORNADA_ESPECIAL = "JORNADA_ESPECIAL"
    NO_LABORABLE = "NO_LABORABLE"


class EstadoAuditoria(str, Enum):
    """Estado de evaluación y amparo de RRHH para una incidencia."""

    PENDIENTE = "PENDIENTE"
    JUSTIFICADO = "JUSTIFICADO"
    INJUSTIFICADO = "INJUSTIFICADO"
    OBSOLETO = "OBSOLETO"


@dataclass(frozen=True)
class Empleado:
    """Entidad de personal en nómina vinculada a su enrolamiento biométrico."""

    id: int | None
    en_no: int
    nombre_completo: str
    cedula: str | None = None
    condicion: CondicionEmpleado = CondicionEmpleado.FIJO
    activo: bool = True

    def __post_init__(self) -> None:
        if self.en_no <= 0:
            raise ValueError(
                "El identificador biométrico 'en_no' debe ser un entero positivo."
            )
        if not self.nombre_completo.strip():
            raise ValueError("El nombre completo del empleado no puede estar vacío.")


@dataclass(frozen=True)
class MarcajeCrudo:
    """Registro inmutable original extraído del archivo biométrico AGL_001.TXT."""

    en_no: int
    fecha_hora: datetime
    modo: int = 1
    id: int | None = None

    def __post_init__(self) -> None:
        if self.en_no <= 0:
            raise ValueError("El identificador 'en_no' debe ser un entero positivo.")


@dataclass(frozen=True)
class Justificacion:
    """Amparo o confirmación manual registrada por RRHH en tabla separada."""

    empleado_id: int
    fecha: date
    estado: EstadoAuditoria
    motivo: str
    id: int | None = None
    creado_en: datetime | None = None
    actualizado_en: datetime | None = None

    def __post_init__(self) -> None:
        if self.empleado_id <= 0:
            raise ValueError("El identificador 'empleado_id' debe ser válido.")
        motivo_limpio = self.motivo.strip()
        if self.estado == EstadoAuditoria.JUSTIFICADO and len(motivo_limpio) < 3:
            raise ValueError(
                "Un justificativo aprobado requiere un motivo con al menos 3 caracteres útiles."
            )
        if len(self.motivo) > 250:
            raise ValueError(
                "El motivo del justificativo no puede exceder los 250 caracteres."
            )


@dataclass(frozen=True)
class ParametrosJornada:
    """Horarios oficiales y tolerancias configurables para el cálculo (Lunes a Viernes 8am a 5pm)."""

    hora_entrada: time = time(8, 0)
    tolerancia_entrada_min: int = 10
    hora_salida_lunes_jueves: time = time(17, 0)
    hora_salida_viernes: time = time(17, 0)
    tolerancia_salida_min: int = 5
    descuento_almuerzo_min: int = 60
    umbral_almuerzo_horas: Decimal = Decimal("5.0")

    @property
    def hora_salida(self) -> time:
        """Horario oficial de salida estándar (17:00 / 5:00 PM)."""
        return self.hora_salida_lunes_jueves


@dataclass(frozen=True)
class Feriado:
    """Día festivo oficial o asueto corporativo no laborable."""

    fecha: date
    descripcion: str
    id: int | None = None


@dataclass(frozen=True)
class JornadaDiaria:
    """Cálculo consolidado de una fecha combinando biometría y justificaciones."""

    empleado_id: int
    fecha: date
    entrada: time | None = None
    salida: time | None = None
    horas_brutas: Decimal = Decimal("0.00")
    horas_netas: Decimal = Decimal("0.00")
    incidencia_detectada: TipoIncidencia = TipoIncidencia.REGULAR
    estado_auditoria: EstadoAuditoria | None = None
    motivo_justificacion: str | None = None
    marcajes_todos: list[time] = field(default_factory=list)
    horas_retraso: Decimal = Decimal("0.00")
    horas_extras: Decimal = Decimal("0.00")
    segundos_retraso: int = 0
    segundos_extras: int = 0


@dataclass(frozen=True)
class ResumenMensualEmpleado:
    """Consolidado mensual de asistencia y KPIs de nómina para un empleado."""

    empleado_id: int
    total_horas_trabajadas: Decimal = Decimal("0.00")
    dias_asistidos: int = 0
    retardos_penalizables: int = 0
    retardos_justificados: int = 0
    salidas_anticipadas_penalizables: int = 0
    salidas_anticipadas_justificadas: int = 0
    faltas_injustificadas: int = 0
    faltas_justificadas: int = 0
    dias_jornada_especial: int = 0
    total_incidencias: int = 0
    total_horas_retraso: Decimal = Decimal("0.00")
    total_horas_extras: Decimal = Decimal("0.00")
    total_segundos_retraso: int = 0
    total_segundos_extras: int = 0

    @property
    def total_retardos(self) -> int:
        return self.retardos_penalizables + self.retardos_justificados

    @property
    def total_faltas(self) -> int:
        return self.faltas_injustificadas + self.faltas_justificadas
