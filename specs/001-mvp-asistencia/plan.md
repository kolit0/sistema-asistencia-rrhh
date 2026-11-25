# Plan de Arquitectura e Implementación: Sistema S500-Attendant

> **Basado en:** [docs/constitution.md](file:///c:/Users/Grupo-It/Desktop/sistema-asistencia-rrhh/docs/constitution.md) y [specs/001-mvp-asistencia/spec.md](file:///c:/Users/Grupo-It/Desktop/sistema-asistencia-rrhh/specs/001-mvp-asistencia/spec.md).  
> **Stack tecnológico:** Python 3.12+, PySide6, SQLite 3, Pandas, OpenPyXL, Pytest y PyInstaller.

---

## 1. Estructura de Módulos del Proyecto

Se establece una arquitectura en capas desacopladas donde `src/core/` contiene lógica de dominio pura (sin dependencias de SQLite ni PySide6), `src/db/` encapsula la persistencia relacional con `PRAGMA foreign_keys = ON;`, `src/services/` orquesta casos de uso y `src/ui/` implementa la interfaz visual en PySide6 mediante DTOs inmutables:

```text
sistema-asistencia-rrhh/
├── docs/
│   └── constitution.md                 # 6 Principios innegociables
├── specs/
│   └── 001-mvp-asistencia/
│       ├── spec.md                     # Especificación refinada en formato EARS
│       └── plan.md                     # Este documento de arquitectura
├── src/
│   ├── __init__.py
│   ├── main.py                         # Punto de entrada de la aplicación PySide6
│   ├── core/                           # Capa de Dominio Pura (Python 3.12, dataclasses, typing)
│   │   ├── __init__.py
│   │   ├── models.py                   # Dataclasses de dominio (Empleado, Marcaje, Incidencia, etc.)
│   │   ├── antirebote.py               # Algoritmo de filtrado de rebotes (<= 5 minutos)
│   │   ├── calculadora.py              # Cálculo de horas brutas, netas y regla de extremos
│   │   ├── detector_incidencias.py     # Clasificación de retardos, salidas anticipadas, huérfanos, etc.
│   │   └── auditor_asistencia.py       # Cruce de horas reales biométricas con justificaciones de nómina
│   ├── db/                             # Capa de Persistencia SQLite Relacional
│   │   ├── __init__.py
│   │   ├── connection.py               # Gestión de conexión, WAL mode y foreign keys activas
│   │   ├── schema.sql                  # DDL de tablas y restricciones relacionales
│   │   ├── migraciones.py              # Creación de tablas e inserción de datos iniciales
│   │   ├── repositorio_empleados.py    # CRUD de personal y sincronización de EnNo
│   │   ├── repositorio_marcajes.py     # Inserción idempotente de marcajes crudos (INSERT OR IGNORE)
│   │   ├── repositorio_justificaciones.py # CRUD relacional vinculado por (empleado_id, fecha)
│   │   └── repositorio_config.py       # Persistencia de horarios de jornada y catálogo de feriados
│   ├── services/                       # Capa de Servicios y Casos de Uso
│   │   ├── __init__.py
│   │   ├── servicio_importador.py      # Respaldo automático SQLite + Parseo de AGL_001.TXT e INFO.XLS
│   │   ├── servicio_asistencia.py      # Orquestador que genera la matriz mensual y DTOs para la UI
│   │   ├── servicio_justificaciones.py # Validación y persistencia de amparos/injustificaciones
│   │   └── servicio_exportador_excel.py# Generación de libro Excel de 2 hojas con OpenPyXL
│   └── ui/                             # Capa de Presentación (PySide6)
│       ├── __init__.py
│       ├── estilos.py                  # Paleta corporativa (#1E3A8A, #F8FAFC) y temas semánticos
│       ├── main_window.py              # Ventana principal Maestro-Detalle
│       ├── componentes/
│       │   ├── __init__.py
│       │   ├── tabla_matriz.py         # QTableView para la cuadrícula mensual con colores de estado
│       │   └── panel_detalle.py        # Panel inferior con desglose de la jornada seleccionada
│       └── dialogos/
│           ├── __init__.py
│           ├── dialogo_justificacion.py# Diálogo modal para registrar/editar Estado y Motivo
│           ├── dialogo_directorio.py   # Gestión del catálogo de empleados
│           └── dialogo_configuracion.py# Ajuste paramétrico de horarios y feriados
└── tests/                              # Pruebas automatizadas (Pytest)
    ├── __init__.py
    ├── conftest.py                     # Fixtures comunes de BD en memoria y datos de prueba
    ├── fixtures/
    │   ├── sample_agl.txt              # Muestra de marcajes biométricos reales con rebotes
    │   └── sample_info.xls             # Muestra de catálogo de personal Asia-Teco
    ├── unit/                           # Pruebas unitarias de src/core/
    │   ├── test_antirebote.py
    │   ├── test_calculadora_horas.py
    │   ├── test_detector_incidencias.py
    │   └── test_auditor_asistencia.py
    └── integration/                    # Pruebas de integración de src/db/ y src/services/
        ├── test_sqlite_integridad.py
        ├── test_repositorio_justificaciones.py
        ├── test_servicio_importador.py
        └── test_exportador_excel.py
```

---

## 2. Esquema de SQLite y Dataclasses de Dominio

### 2.1 Esquema DDL de SQLite (`schema.sql`)

El esquema garantiza la integridad referencial (`PRAGMA foreign_keys = ON;`), la inmutabilidad de los marcajes crudos y la unicidad estricta para justificaciones:

```sql
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;

-- 1. Catálogo maestro de personal
CREATE TABLE IF NOT EXISTS empleados (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    en_no INTEGER UNIQUE NOT NULL,               -- Identificador biométrico en S500CD
    cedula TEXT UNIQUE,                         -- Documento de identidad o código de nómina
    nombre_completo TEXT NOT NULL,
    condicion TEXT NOT NULL DEFAULT 'Fijo' CHECK(condicion IN ('Fijo', 'Eventual')),
    activo INTEGER NOT NULL DEFAULT 1 CHECK(activo IN (0, 1)),
    creado_en TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_empleados_enno ON empleados(en_no);

-- 2. Marcajes crudos del escáner AGL_001.TXT (Estrictamente inmutable)
CREATE TABLE IF NOT EXISTS marcajes_crudos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    en_no INTEGER NOT NULL,
    fecha_hora TEXT NOT NULL,                   -- Formato ISO: 'YYYY-MM-DD HH:MM:SS'
    modo INTEGER DEFAULT 1,                     -- Modo de verificación (facial, huella, etc.)
    creado_en TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(en_no, fecha_hora),
    FOREIGN KEY (en_no) REFERENCES empleados(en_no) ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS idx_marcajes_enno_fecha ON marcajes_crudos(en_no, fecha_hora);

-- 3. Tabla de Justificaciones y Amparos de RRHH
CREATE TABLE IF NOT EXISTS justificaciones (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    empleado_id INTEGER NOT NULL,
    fecha TEXT NOT NULL,                        -- Formato: 'YYYY-MM-DD'
    estado TEXT NOT NULL CHECK(estado IN ('JUSTIFICADO', 'INJUSTIFICADO', 'OBSOLETO')),
    motivo TEXT NOT NULL,                       -- Motivo detallado (máx. 250 chars)
    creado_en TEXT DEFAULT CURRENT_TIMESTAMP,
    actualizado_en TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(empleado_id, fecha),
    FOREIGN KEY (empleado_id) REFERENCES empleados(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_justificaciones_emp_fecha ON justificaciones(empleado_id, fecha);

-- 4. Catálogo de días festivos y asuetos de la empresa
CREATE TABLE IF NOT EXISTS feriados (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha TEXT UNIQUE NOT NULL,                 -- Formato: 'YYYY-MM-DD'
    descripcion TEXT NOT NULL
);

-- 5. Parámetros de configuración de jornada laboral
CREATE TABLE IF NOT EXISTS configuracion_jornada (
    clave TEXT PRIMARY KEY,
    valor TEXT NOT NULL
);

-- Valores predeterminados de configuración
INSERT OR IGNORE INTO configuracion_jornada (clave, valor) VALUES 
('hora_entrada', '08:00'),
('tolerancia_entrada_min', '10'),
('hora_salida_lunes_jueves', '17:00'),
('hora_salida_viernes', '17:00'),
('tolerancia_salida_min', '5'),
('descuento_almuerzo_min', '60'),
('umbral_almuerzo_horas', '5.0');
```

---

### 2.2 Dataclasses de Dominio (`src/core/models.py`)

Tipado estricto en Python 3.12 para garantizar inmutabilidad y seguridad de tipos en la lógica de negocio:

```python
from dataclasses import dataclass, field
from datetime import date, datetime, time
from decimal import Decimal
from enum import Enum
from typing import Optional


class CondicionEmpleado(str, Enum):
    FIJO = "Fijo"
    EVENTUAL = "Eventual"


class TipoIncidencia(str, Enum):
    REGULAR = "REGULAR"
    RETARDO = "RETARDO"
    SALIDA_ANTICIPADA = "SALIDA_ANTICIPADA"
    RETARDO_Y_SALIDA = "RETARDO + SALIDA_ANTICIPADA"
    MARCAJE_HUERFANO = "MARCAJE_HUERFANO"
    INASISTENCIA = "INASISTENCIA"
    JORNADA_ESPECIAL = "JORNADA_ESPECIAL"  # Fines de semana o feriados con marcaje
    NO_LABORABLE = "NO_LABORABLE"  # Fines de semana o feriados sin marcaje


class EstadoAuditoria(str, Enum):
    PENDIENTE = "PENDIENTE"  # Anomalía detectada sin auditar (Ámbar)
    JUSTIFICADO = "JUSTIFICADO"  # Amparada por RRHH (Azul)
    INJUSTIFICADO = "INJUSTIFICADO"  # Confirmada como no amparada (Rojo)
    OBSOLETO = "OBSOLETO"  # Reimportación aportó marcajes completos


@dataclass(frozen=True)
class Empleado:
    id: int
    en_no: int
    nombre_completo: str
    cedula: Optional[str] = None
    condicion: CondicionEmpleado = CondicionEmpleado.FIJO
    activo: bool = True


@dataclass(frozen=True)
class MarcajeCrudo:
    id: Optional[int]
    en_no: int
    fecha_hora: datetime
    modo: int = 1


@dataclass(frozen=True)
class Justificacion:
    id: Optional[int]
    empleado_id: int
    fecha: date
    estado: EstadoAuditoria
    motivo: str
    creado_en: Optional[datetime] = None
    actualizado_en: Optional[datetime] = None


@dataclass(frozen=True)
class ParametrosJornada:
    hora_entrada: time = time(8, 0)
    tolerancia_entrada_min: int = 10
    hora_salida_lunes_jueves: time = time(17, 0)
    hora_salida_viernes: time = time(17, 0)
    tolerancia_salida_min: int = 5
    descuento_almuerzo_min: int = 60
    umbral_almuerzo_horas: Decimal = Decimal("5.0")


@dataclass(frozen=True)
class JornadaDiaria:
    empleado_id: int
    fecha: date
    entrada: Optional[time] = None
    salida: Optional[time] = None
    horas_brutas: Decimal = Decimal("0.00")
    horas_netas: Decimal = Decimal("0.00")
    incidencia_detectada: TipoIncidencia = TipoIncidencia.REGULAR
    estado_auditoria: EstadoAuditoria = EstadoAuditoria.PENDIENTE
    motivo_justificacion: Optional[str] = None
    marcajes_todos: list[time] = field(default_factory=list)
```

---

## 3. Algoritmo de Cálculo Diario (Biometría + Justificaciones)

El algoritmo opera en `src/core/auditor_asistencia.py` combinando la inmutabilidad de los marcajes reales con las decisiones de auditoría para generar los datos finales de nómina sin alterar la historia biométrica:

```mermaid
flowchart TD
    A["1. Marcajes crudos del día para (empleado, fecha)"] --> B["2. Filtro Anti-Rebote: descarta marcajes con delta <= 5 min"]
    B --> C{"3. ¿Cantidad de marcajes válidos en el día?"}
    
    C -- "0 marcajes" --> D{"¿Es día hábil de calendario?"}
    D -- "Sí (Lu-Vi no feriado)" --> D1["Incidencia: INASISTENCIA | Horas Netas: 0.00"]
    D -- "No (Feriado o Fin de semana)" --> D2["Incidencia: NO_LABORABLE | Horas Netas: 0.00"]
    
    C -- "1 marcaje" --> E["Incidencia: MARCAJE_HUERFANO | Horas Netas: 0.00"]
    
    C -- ">= 2 marcajes" --> F["Regla de Extremos: Entrada = MIN, Salida = MAX"]
    F --> G["Horas Brutas = Salida - Entrada"]
    G --> H{"¿Horas Brutas >= Umbral Almuerzo?"}
    H -- "Sí" --> H1["Horas Netas = Horas Brutas - Descuento Almuerzo"]
    H -- "No" --> H2["Horas Netas = Horas Brutas"]
    
    H1 --> I["Evaluación de Umbrales Oficiales de Jornada"]
    H2 --> I
    I --> J{"Detección de anomalías de horario"}
    J --> J1["Entrada > HoraEntrada + Tol: RETARDO"]
    J --> J2["Salida < HoraSalida - Tol: SALIDA_ANTICIPADA"]
    J --> J3["Retardo + Salida: RETARDO + SALIDA_ANTICIPADA"]
    J --> J4["Dentro de horario: REGULAR"]
    
    D1 --> K["4. Búsqueda de Justificación en BD por (empleado_id, fecha)"]
    E --> K
    J1 --> K
    J2 --> K
    J3 --> K
    J4 --> K
    
    K --> L{"¿Existe registro en tabla justificaciones?"}
    L -- "No existe registro" --> M["Estado: PENDIENTE (Ámbar) | Penaliza en totales de nómina si hay incidencia"]
    L -- "Estado = JUSTIFICADO" --> N["Estado: JUSTIFICADO (Azul) | Exonera penalización en nómina | Preserva Horas Netas reales"]
    L -- "Estado = INJUSTIFICADO" --> O["Estado: INJUSTIFICADO (Rojo) | Confirma penalización para descuento en nómina"]
```

### Reglas de Cómputo para Resumen Mensual de Nómina:
1. **Horas Netas Reales:** Se calculan estrictamente a partir de los marcajes reales del reloj biométrico (0.00 en inasistencias y huérfanos).
2. **Días Asistidos:** Se incrementa en +1 si `horas_netas > 0` o si la jornada tuvo asistencia efectiva.
3. **Faltas Injustificadas (a descontar):** Sumatoria de jornadas con `INASISTENCIA` o `MARCAJE_HUERFANO` cuyo estado sea `PENDIENTE` o `INJUSTIFICADO`.
4. **Faltas Justificadas (exoneradas):** Sumatoria de jornadas con `INASISTENCIA` o `MARCAJE_HUERFANO` cuyo estado sea `JUSTIFICADO`.
5. **Retardos Penalizables:** Retardos no justificados (`PENDIENTE` o `INJUSTIFICADO`).
6. **Retardos Amparados:** Retardos marcados como `JUSTIFICADO` (no generan descuento de tiempo).

---

## 4. Diseño de Interfaz (PySide6)

Siguiendo el Principio 2 de la Constitución (separación estricta de UI y lógica) y los colores corporativos (`#1E3A8A`, `#F8FAFC`), la interfaz se estructura en un modelo **Maestro-Detalle con Diálogo Modal de Justificación**:

### 4.1 Boceto de la Ventana Principal (`src/ui/main_window.py`)

```text
+-------------------------------------------------------------------------------------------------------+
|  [LOGO RRHH]  SISTEMA DE ASISTENCIA E INCIDENCIAS S500-ATTENDANT          [Periodo: Octubre 2026 v]   |
|  [Importar AGL_001.TXT]  [Importar INFO.XLS]  [Directorio Personal]  [Ajustes]  [Exportar Excel (XLSX)]|
+-------------------------------------------------------------------------------------------------------+
| PANEL SUPERIOR: MATRIZ MENSUAL (QTableView con DTOs de src/core/)                                     |
| Ítem | Cédula    | Empleado            | 01 | 02 | 03 | ... | 31 | Asist | Ret. | F.Just | F.Inj  |
| 1    | V-1234567 | CARLOS PÉREZ        | 8.0| 7.5| R  | ... | 8.0|  21   |  1   |   0    |   0    |
| 2    | V-2345678 | MARÍA RODRÍGUEZ     | 8.0| F  | FJ | ... | 8.0|  20   |  0   |   1    |   1    |
| (Verde: Jornada normal | Azul: Justificada | Rojo: Injustificada | Ámbar: Pendiente auditoría)         |
+-------------------------------------------------------------------------------------------------------+
| PANEL INFERIOR: DETALLE DE JORNADA SELECCIONADA (Al hacer clic en una celda de la matriz)              |
| Empleado: CARLOS PÉREZ | Fecha: 2026-10-03 (Viernes) | Horario Oficial: 08:00 - 17:00                 |
| Entrada: 08:24 (Retardo de 14 min)  | Salida: 17:05 (Cumplida) | Horas Netas: 7.68 hrs                 |
| Incidencia Detectada: RETARDO       | Estado Actual: PENDIENTE DE REVISIÓN                            |
| Motivo / Justificativo: [ Ninguno registrado                                            ]             |
|                                                                                                       |
| [ Botón: Justificar / Auditar Incidencia ]      [ Botón: Limpiar / Revertir Justificación ]           |
+-------------------------------------------------------------------------------------------------------+
```

### 4.2 Diálogo Modal de Justificación (`src/ui/dialogos/dialogo_justificacion.py`)

Al presionar el botón **"Justificar / Auditar Incidencia"** (o hacer doble clic en una celda con incidencia):

```text
+---------------------------------------------------------------------+
|  Auditoría de Incidencia — CARLOS PÉREZ (2026-10-03)                |
+---------------------------------------------------------------------+
|  Incidencia Detectada: RETARDO (Entrada: 08:24, Tolerancia: 08:10)  |
|                                                                     |
|  Estado de la Incidencia (*):                                       |
|  (•) Justificado (Exonera descuento en nómina)                      |
|  ( ) Injustificado (Aplica penalización / descuento)                |
|                                                                     |
|  Motivo / Observación (* Obligatorio para estado Justificado):      |
|  +---------------------------------------------------------------+  |
|  | Presentó constancia de consulta médica en IVSS a las 09:00 am |  |
|  |                                                               |  |
|  +---------------------------------------------------------------+  |
|  Caracteres: 58 / 250                                               |
|                                                                     |
|  [ Guardar Justificación ]                   [ Cancelar ]           |
+---------------------------------------------------------------------+
```

- **Validación en caliente en la UI:** El botón `[Guardar Justificación]` se deshabilita si se selecciona `Justificado` y el campo de texto tiene menos de 3 caracteres no vacíos.

---

## 5. Estrategia de Testing (Pytest)

En estricto cumplimiento del Principio 4 de la Constitución (cobertura del 100% de la lógica de negocio y persistencia con `pytest -v --tb=short` y `ruff check .`):

### 5.1 Niveles de Prueba
1. **Pruebas Unitarias Aisladas (`tests/unit/`):**
   - Sin base de datos ni interfaz gráfica. Prueba matemática pura de la lógica en `src/core/`.
2. **Pruebas de Integración con Base de Datos (`tests/integration/`):**
   - Base de datos SQLite en memoria (`sqlite3.connect(':memory:')`) con `PRAGMA foreign_keys = ON;`.
3. **Pruebas de Servicios End-to-End:**
   - Parseo de archivo de texto `AGL_001.TXT` real $\to$ Ingesta $\to$ Auditoría $\to$ Exportación a archivo Excel físico en carpeta temporal, validando que OpenPyXL genere las 2 hojas exactas.

### 5.2 Batería de Pruebas Planificadas:
- `test_antirebote_consecutivo`: Descarta marcajes a 1, 2, 3 y 5 min; conserva a 6 min.
- `test_regla_extremos_tres_o_mas_marcajes`: Valida que con 4 marcajes en el día tome el 1° y el 4°.
- `test_descuento_almuerzo`: Verifica que jornadas $\ge 5$ horas descuenten 60 min y jornadas $< 5$ horas no lo descuenten.
- `test_clasificacion_retardo_y_salida_anticipada`: Verifica los umbrales de Lu-Ju y Viernes.
- `test_clasificacion_huerfano_e_inasistencia`: Verifica 1 marcaje y 0 marcajes en día hábil.
- `test_exoneracion_nomina_al_justificar`: Verifica que un día con `RETARDO` marcado como `JUSTIFICADO` sume en "Faltas/Retardos Justificados" y se reste de "Descuentos".
- `test_validacion_motivo_no_vacio`: Lanza excepción de dominio `ValueError` si se intenta instanciar o guardar un justificativo sin motivo.
- `test_limpieza_justificacion`: Verifica que `DELETE` elimine el registro y la jornada vuelva a estado `PENDIENTE`.
- `test_integridad_referencial_sqlite`: Verifica que intentar insertar un marcaje o justificación con un empleado inexistente falle con `sqlite3.IntegrityError`.
- `test_importacion_idempotente`: Verifica que importar el mismo `AGL_001.TXT` 3 veces produzca exactamente la misma cantidad de filas sin duplicados.
- `test_exportacion_excel_dos_hojas`: Verifica con `openpyxl.load_workbook` que existan las hojas `"Matriz Mensual"` y `"Detalle de Incidencias"`.

---

## 6. Matriz de Trazabilidad de Requisitos (RF-1 a RF-11)

| Requisito EARS | Componente / Módulo | Clases / Funciones Clave | Tabla DB Afectada | Suite de Test |
| :--- | :--- | :--- | :--- | :--- |
| **RF-1** (Importación Idempotente y Backup) | `src/services/servicio_importador.py` | `ImportadorService.importar_agl()` | `marcajes_crudos` | `test_servicio_importador.py` |
| **RF-2** (Filtro Anti-Rebote <= 5 min) | `src/core/antirebote.py` | `filtrar_rebotes()` | N/A (Dominio puro) | `test_antirebote.py` |
| **RF-3** (Regla de Extremos y Almuerzo) | `src/core/calculadora.py` | `calcular_horas_jornada()` | N/A (Dominio puro) | `test_calculadora_horas.py` |
| **RF-4** (Clasificación de Incidencias) | `src/core/detector_incidencias.py` | `clasificar_incidencia()` | N/A (Dominio puro) | `test_detector_incidencias.py` |
| **RF-5** (Formulario y Validación de Motivo) | `src/services/servicio_justificaciones.py`<br>`src/ui/dialogos/dialogo_justificacion.py` | `JustificacionService.guardar()`<br>`DialogoJustificacion` | `justificaciones` | `test_repositorio_justificaciones.py` |
| **RF-6** (Inmutabilidad e Impacto en Nómina) | `src/core/auditor_asistencia.py`<br>`src/db/repositorio_justificaciones.py` | `AuditorAsistencia.auditar_periodo()` | `justificaciones` | `test_auditor_asistencia.py` |
| **RF-7** (Exportación a Excel en 2 Hojas) | `src/services/servicio_exportador_excel.py` | `ExportadorExcel.generar_libro()` | N/A (Lectura) | `test_exportador_excel.py` |
| **RF-8** (Parámetros de Jornada) | `src/db/repositorio_config.py`<br>`src/ui/dialogos/dialogo_configuracion.py` | `ConfiguracionRepository` | `configuracion_jornada` | `test_sqlite_integridad.py` |
| **RF-9** (Directorio de Personal y EnNo) | `src/db/repositorio_empleados.py`<br>`src/ui/dialogos/dialogo_directorio.py` | `EmpleadoRepository` | `empleados` | `test_sqlite_integridad.py` |
| **RF-10** (Calendario y Feriados) | `src/db/repositorio_config.py`<br>`src/core/detector_incidencias.py` | `FeriadosRepository` | `feriados` | `test_sqlite_integridad.py` |
| **RF-11** (UI Maestro-Detalle PySide6) | `src/ui/main_window.py`<br>`src/ui/componentes/` | `MainWindow`, `TablaMatriz`, `PanelDetalle` | N/A (Presentación DTOs) | Validado manualmente |

