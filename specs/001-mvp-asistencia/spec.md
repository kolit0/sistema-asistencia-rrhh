# Spec 001 — Motor de Auditoría y Justificación de Incidencias Biométricas

## Contexto y objetivo
Los reportes crudos del terminal biométrico facial Asia-Teco S500CD (`AGL_001.TXT` e `INFO.XLS`) presentan inconsistencias por omisiones de marcaje, rebotes de sensor y desfases de reloj (RTC). Esta aplicación de escritorio Windows (offline-first) normaliza, almacena y audita dichos registros, calculando horas de jornada e identificando incidencias laborales. Como valor añadido crítico, el sistema provee un módulo de auditoría de RRHH para amparar o clasificar incidencias mediante justificativos almacenados en tablas relacionales independientes, exportando informes ejecutivos a Excel listos para nómina.

## Usuarios / actores
- **Analista de Recursos Humanos:** Importa archivos biométricos, revisa incidencias del período, gestiona justificativos manuales en línea, administra el directorio de personal y exporta informes ejecutivos a Excel.

## Historias de usuario
- **H1:** Como Analista de RRHH, quiero importar `AGL_001.TXT` e `INFO.XLS` a una base de datos local SQLite con respaldo previo e inserción idempotente, asegurando la inmutabilidad de los marcajes originales.
- **H2:** Como Analista de RRHH, quiero filtrar la información por Mes/Año para visualizar la matriz de asistencia mensual consolidada y el detalle diario de cada trabajador.
- **H3:** Como Analista de RRHH, quiero que el motor de cálculo detecte y clasifique automáticamente Retardos, Salidas Anticipadas, Marcajes Huérfanos, Inasistencias y Jornadas Especiales en feriados/fines de semana.
- **H4:** Como Analista de RRHH, quiero seleccionar cualquier jornada en la matriz y gestionar su justificación en el panel inferior (marcar como `Justificado` con motivo obligatorio, `Injustificado` o revertir a `Pendiente`), para que el reporte de nómina refleje con precisión las exoneraciones de descuento.
- **H5:** Como Analista de RRHH, quiero exportar un libro Excel (`.xlsx`) estructurado en dos hojas: Matriz Mensual de totales y Detalle de Incidencias auditadas con sus observaciones.

---

## Modelo de Datos Relacional y Esquema SQLite

Para cumplir con el Principio 3 de la Constitución (integridad referencial y unicidad estricta), el esquema de persistencia se define bajo `PRAGMA foreign_keys = ON;`:

1. **`empleados`**:
   - `id INTEGER PRIMARY KEY AUTOINCREMENT`
   - `en_no INTEGER UNIQUE NOT NULL` (identificador biométrico del reloj)
   - `cedula TEXT UNIQUE` (cédula o código de nómina)
   - `nombre_completo TEXT NOT NULL`
   - `condicion TEXT NOT NULL DEFAULT 'Fijo' CHECK(condicion IN ('Fijo', 'Eventual'))`
   - `activo INTEGER NOT NULL DEFAULT 1 CHECK(activo IN (0, 1))`

2. **`marcajes_crudos`** (Inmutable):
   - `id INTEGER PRIMARY KEY AUTOINCREMENT`
   - `en_no INTEGER NOT NULL`
   - `fecha_hora TEXT NOT NULL` (formato ISO `YYYY-MM-DD HH:MM:SS`)
   - `modo INTEGER DEFAULT 1`
   - `UNIQUE(en_no, fecha_hora)`
   - `FOREIGN KEY (en_no) REFERENCES empleados(en_no) ON DELETE RESTRICT`

3. **`justificaciones`**:
   - `id INTEGER PRIMARY KEY AUTOINCREMENT`
   - `empleado_id INTEGER NOT NULL`
   - `fecha TEXT NOT NULL` (formato `YYYY-MM-DD`)
   - `estado TEXT NOT NULL CHECK(estado IN ('JUSTIFICADO', 'INJUSTIFICADO', 'OBSOLETO'))`
   - `motivo TEXT NOT NULL` (longitud máxima 250 caracteres sanitizados)
   - `creado_en TEXT DEFAULT CURRENT_TIMESTAMP`
   - `actualizado_en TEXT DEFAULT CURRENT_TIMESTAMP`
   - `UNIQUE(empleado_id, fecha)`
   - `FOREIGN KEY (empleado_id) REFERENCES empleados(id) ON DELETE CASCADE`

4. **`feriados`**:
   - `id INTEGER PRIMARY KEY AUTOINCREMENT`
   - `fecha TEXT UNIQUE NOT NULL` (formato `YYYY-MM-DD`)
   - `descripcion TEXT NOT NULL`

5. **`configuracion_jornada`**:
   - `clave TEXT PRIMARY KEY`
   - `valor TEXT NOT NULL`

---

## Requisitos funcionales (criterios de aceptación en EARS)

### 1. Ingesta y Respaldo de Datos
- **RF-1 (Importación Idempotente y Respaldo Automático):** CUANDO el analista seleccione un archivo `AGL_*.TXT` para importar, EL SISTEMA generará en primer lugar una copia de seguridad en disco de la base de datos SQLite (`asistencia_backup_YYYYMMDD_HHMMSS.sqlite`) e insertará los marcajes con `INSERT OR IGNORE` según la clave compuesta `(en_no, fecha_hora)`. Las justificaciones y configuraciones previas se conservarán intactas.
- **RF-2 (Filtro Anti-Rebote):** SI existen marcajes consecutivos para un mismo `en_no` con una diferencia temporal $\le 5$ minutos, ENTONCES EL SISTEMA conservará únicamente el primer marcaje cronológico como válido, descartando los rebotes en la capa de dominio.
- **RF-9 (Directorio y Sincronización de Personal):** CUANDO se importen archivos `INFO.XLS` o `AGL_001.TXT`, EL SISTEMA registrará automáticamente en la tabla `empleados` cualquier `en_no` no existente previamente. EL SISTEMA DEBE proveer un módulo de Directorio en la interfaz para completar y actualizar nombres, cédula, condición (`Fijo` o `Eventual`) y estado activo/inactivo.

### 2. Motor de Cálculo de Jornadas e Incidencias (Dominio Puro en `src/core/`)
- **RF-3 (Cálculo Diario y Regla de Extremos):** 
  - SI un empleado tiene dos o más marcajes válidos en una misma fecha, ENTONCES EL SISTEMA asignará el marcaje mínimo como Entrada y el máximo como Salida, descartando marcajes intermedios para el cálculo de horas.
  - `Horas Brutas = Salida - Entrada`.
  - SI `Horas Brutas` $\ge$ umbral configurado de almuerzo (por defecto 5.0 horas), ENTONCES `Horas Netas = Horas Brutas - Descuento Almuerzo` (por defecto 60 minutos); en caso contrario, `Horas Netas = Horas Brutas`.
  - SI existe exactamente un marcaje en el día laboral, ENTONCES EL SISTEMA clasificará la jornada como `MARCAJE_HUERFANO` con 0.00 horas netas.
  - SI existen cero marcajes en un día laboral, ENTONCES EL SISTEMA clasificará la jornada como `INASISTENCIA` con 0.00 horas netas.
- **RF-4 (Detección y Clasificación de Incidencias):** MIENTRAS se evalúa una jornada de calendario para un empleado, EL SISTEMA determinará las siguientes incidencias:
  - `RETARDO`: SI la Entrada > (Hora oficial de entrada + minutos de tolerancia).
  - `SALIDA_ANTICIPADA`: SI la Salida < (Hora oficial de salida - minutos de tolerancia de salida).
  - `MARCAJE_HUERFANO`: SI existe exactamente un marcaje en día laborable.
  - `INASISTENCIA`: SI existen cero marcajes en día laborable de lunes a viernes (no feriado).
  - `JORNADA_ESPECIAL`: SI se registran marcajes en días sábado, domingo o días registrados en la tabla `feriados`.
  - *Incidencias Múltiples:* SI en una misma jornada coinciden Retardo y Salida Anticipada, EL SISTEMA compondrá la etiqueta combinada `RETARDO + SALIDA_ANTICIPADA` a nivel diario.
- **RF-8 (Configuración Paramétrica de Jornadas):** EL SISTEMA DEBE almacenar y permitir la edición de:
  - Hora oficial de entrada (por defecto `08:00`) y tolerancia de retardo (por defecto `10` min).
  - Hora oficial de salida Lu-Ju (por defecto `17:00`) y tolerancia de salida anticipada (por defecto `5` min).
  - Hora oficial de salida Viernes (por defecto `17:00`) y tolerancia (por defecto `5` min). (Horario unificado Lu-Vi 8am a 5pm).
  - Descuento de almuerzo (por defecto `60` min) y umbral mínimo de aplicación (por defecto `5.0` horas).
  CUANDO el usuario guarde cambios en la configuración, EL SISTEMA recalculará las incidencias del período seleccionado.
- **RF-10 (Calendario Laboral y Feriados):** EL SISTEMA DEBE incluir un catálogo precargado de días feriados oficiales, permitiendo añadir o eliminar asuetos de la empresa. MIENTRAS se evalúa el mes, EL SISTEMA excluirá los feriados y fines de semana del cálculo de `INASISTENCIA`.

### 3. Módulo de Auditoría y Justificativos
- **RF-5 (Ciclo de Vida y Formulario de Justificación):**
  - MIENTRAS una incidencia detectada no haya sido auditada por RRHH, su estado será `PENDIENTE` (representada visualmente en color Ámbar/Naranja).
  - CUANDO el analista decida justificar una jornada, EL SISTEMA exigirá seleccionar el Estado (`JUSTIFICADO` o `INJUSTIFICADO`) y el campo `Motivo`.
  - SI el estado es `JUSTIFICADO`, ENTONCES EL SISTEMA validará que el campo `Motivo` contenga al menos 3 caracteres no vacíos (sanitizando saltos de línea y limitando a 250 caracteres).
  - SI el estado es `INJUSTIFICADO`, ENTONCES el campo `Motivo` será opcional (asumiendo `"Sin justificativo"` por defecto).
  - CUANDO el usuario presione la acción "Limpiar / Revertir", EL SISTEMA eliminará el registro de la tabla `justificaciones`, retornando la incidencia a estado `PENDIENTE`.
- **RF-6 (Inmutabilidad e Impacto en Nómina):**
  - Las justificaciones se guardarán exclusivamente en la tabla `justificaciones` vinculadas por `(empleado_id, fecha)`. **Bajo ninguna circunstancia se alterarán los registros de `marcajes_crudos`**.
  - CUANDO una jornada sea marcada como `JUSTIFICADO`, EL SISTEMA mantendrá las horas biométricas reales calculadas (0.00 en inasistencias o huérfanos) y contabilizará el día en la columna "Días Justificados", exonerándolo de la columna "Faltas Injustificadas a Descontar".
  - SI una reimportación posterior aporta un marcaje faltante que transforma un día previamente justificado en jornada normal cumplida, EL SISTEMA actualizará el estado de la justificación previa a `OBSOLETO`, preservando la trazabilidad sin penalizar al trabajador.

### 4. Presentación y Reportes
- **RF-11 (Interfaz de Usuario Maestro-Detalle en PySide6):**
  - EL SISTEMA estructurará la ventana principal en dos paneles:
    - *Panel Superior (Maestro):* Tabla de matriz mensual con selector de Mes/Año. Celdas con codificación semántica corporativa:
      - Verde (`#10B981` / fondo `#ECFDF5`): Jornada cumplida sin incidencias.
      - Azul Corporativo (`#1E3A8A` / fondo `#EFF6FF`): Incidencia `JUSTIFICADA`.
      - Rojo (`#EF4444` / fondo `#FEF2F2`): Incidencia `INJUSTIFICADA`.
      - Ámbar (`#F59E0B` / fondo `#FFFBEB`): Incidencia `PENDIENTE` de auditoría.
      - Gris neutro: Fines de semana y feriados no laborados.
    - *Panel Inferior (Detalle en Línea):* Al hacer clic en cualquier celda de la matriz, el panel inferior mostrará la ficha del día: horas Entrada/Salida, tipo de incidencia calculada, campos de edición rápida (`Estado`, `Motivo`) y botones [Guardar Justificación] y [Limpiar / Revertir].
  - Todas las celdas, colores y cálculos mostrados en la UI deben ser consumidos desde DTOs generados en `src/core/`, sin lógica ni consultas SQL en las clases de `src/ui/` (Principio 2).
- **RF-7 (Exportación a Excel Especializado con OpenPyXL):** CUANDO el analista presione "Exportar a Excel", EL SISTEMA generará un archivo `.xlsx` con dos hojas formateadas:
  - *Hoja 1 ("Matriz Mensual"):* Empleados vs días del mes con horas netas trabajadas, y columnas finales de resumen: `Días Asistidos`, `Retardos`, `Faltas Justificadas` y `Faltas Injustificadas`.
  - *Hoja 2 ("Detalle de Incidencias"):* Reporte tabular con columnas: `Fecha`, `Cédula`, `Nombre y Apellidos`, `Incidencia`, `Entrada`, `Salida`, `Estado Auditoría` (`Justificado` / `Injustificado` / `Pendiente`) y `Motivo Sanitizado`.

---

## Requisitos no funcionales
- **Rendimiento:** Cambio de mes, recálculo de matriz o guardado de un justificativo en menos de 200 ms.
- **Portabilidad:** Aplicación autónoma ejecutable en Windows 10/11 sin requerir Python instalado (PyInstaller `build.spec`).
- **Arquitectura:** Separación estricta de 4 capas:
  - `src/core/`: Entidades de dominio, anti-rebote, motor de cálculo de horas y clasificación de incidencias (Python puro, sin dependencias de UI).
  - `src/db/`: Conexión SQLite, migraciones, repositorios con consultas parametrizadas.
  - `src/services/`: Coordinación entre persistencia, importador de archivos, generador de DTOs y exportador Excel.
  - `src/ui/`: Vistas y componentes PySide6 (solo presentación y captura de eventos).

---

## Casos límite cubiertos
1. **Día con doble anomalía (Retardo + Salida Anticipada):** Se ampara bajo un único justificativo diario `(empleado_id, fecha)` y se detalla en el Excel con la etiqueta combinada.
2. **Justificación con motivo en blanco:** La interfaz y la capa de dominio impiden guardar con estado `JUSTIFICADO` si el motivo está vacío o tiene menos de 3 caracteres útiles.
3. **Reversión de auditoría errónea:** El botón "Limpiar" ejecuta `DELETE FROM justificaciones` eliminando el registro para devolver la incidencia a `PENDIENTE`.
4. **Marcajes huérfanos e inasistencias justificadas:** Mantienen 0.00 horas trabajadas en la matriz biométrica y suman al contador de "Faltas Justificadas", amparando el día para nómina con su motivo adjunto.
5. **Reimportación masiva con datos complementarios:** `INSERT OR IGNORE` no altera datos existentes; si un día previamente justificado ahora cuenta con marcajes completos válidos, la justificación se marca como `OBSOLETO` sin corromper el cálculo actual.
6. **Sanitización de entradas de texto:** Saltos de línea y caracteres especiales en el motivo son limpiados antes de persistir y exportar a Excel.

---

## Criterios de finalización y Testing (Pytest)
- Cobertura del 100% en `src/core/` y `src/db/` evaluada con `pytest --cov=src tests/`.
- Fixtures deterministas en `tests/fixtures/`:
  - `sample_agl.txt`: Marcajes con rebotes (< 5 min), entradas puntuales, retardos, salidas anticipadas y marcajes huérfanos.
  - `sample_info.xls`: Mapeo de `en_no` a nombres y departamentos.
  - `calendar_test.json`: Feriados y asuetos de prueba.
- Pruebas unitarias e integrales obligatorias:
  - `test_antirebote`: Verifica el descarte de marcajes consecutivos a $\le 5$ min.
  - `test_calculo_extremos_almuerzo`: Verifica horas brutas vs horas netas con descuento de almuerzo.
  - `test_clasificacion_incidencias`: Verifica las 5 clases de incidencias y combinaciones múltiples.
  - `test_crud_justificaciones`: Verifica inserción, actualización, validación de motivo no vacío y reversión (borrado).
  - `test_integridad_referencial_sqlite`: Verifica que `PRAGMA foreign_keys = ON;` impida justificaciones huérfanas o claves foráneas inválidas.
  - `test_exportador_excel`: Verifica la estructura exacta de las 2 hojas generadas.
