# Plan de Tareas de Implementación: Sistema S500-Attendant

> **Especificación:** [specs/001-mvp-asistencia/spec.md](file:///c:/Users/Grupo-It/Desktop/sistema-asistencia-rrhh/specs/001-mvp-asistencia/spec.md)  
> **Plan de Arquitectura:** [specs/001-mvp-asistencia/plan.md](file:///c:/Users/Grupo-It/Desktop/sistema-asistencia-rrhh/specs/001-mvp-asistencia/plan.md)  
> **Constitución:** [docs/constitution.md](file:///c:/Users/Grupo-It/Desktop/sistema-asistencia-rrhh/docs/constitution.md)

---

## Tareas

- [x] **T1: Modelos de Dominio y Capa de Persistencia SQLite Base**
  - Crear `src/core/models.py` con Dataclasses inmutables y tipadas (`Empleado`, `MarcajeCrudo`, `Justificacion`, `ParametrosJornada`, `JornadaDiaria`, `TipoIncidencia`, `EstadoAuditoria`, `CondicionEmpleado`).
  - Crear `src/db/connection.py`, `src/db/schema.sql` y `src/db/migraciones.py` con `PRAGMA foreign_keys = ON;`, `PRAGMA journal_mode = WAL;` y DDL relacional (`empleados`, `marcajes_crudos`, `justificaciones`, `feriados`, `configuracion_jornada`).
  - Crear fixtures de prueba y tests unitarios/integración en `tests/unit/test_models.py` y `tests/integration/test_sqlite_integridad.py`.
  - *Cubre:* RF-3, RF-5, RF-6, RF-8, RF-9, RF-10.

- [x] **T2: Algoritmo de Dominio: Anti-Rebote y Calculadora de Horas Extremos + Almuerzo**
  - Implementar `src/core/antirebote.py` (filtro <= 5 min) y `src/core/calculadora.py` (Regla de Extremos y deducción de almuerzo).
  - Pruebas unitarias en `tests/unit/test_antirebote.py` y `tests/unit/test_calculadora_horas.py`, e integración en `tests/test_db.py`.
  - *Cubre:* RF-2, RF-3.

- [x] **T3: Detector y Clasificador de Incidencias Diarias**
  - Implementar `src/core/detector_incidencias.py` (`RETARDO`, `SALIDA_ANTICIPADA`, `MARCAJE_HUERFANO`, `INASISTENCIA`, `JORNADA_ESPECIAL` y combinaciones).
  - Pruebas unitarias en `tests/unit/test_detector_incidencias.py`.
  - *Cubre:* RF-4, RF-10.

- [x] **T4: Servicio Exportador de Excel Especializado (OpenPyXL en 2 Hojas)**
  - Implementar `src/services/servicio_exportador_excel.py` (Hoja 1 Matriz Mensual + Hoja 2 Detalle de Incidencias auditadas).
  - Pruebas de integración en `tests/integration/test_exportador_excel.py`.
  - *Cubre:* RF-7.

- [x] **T5: Interfaz de Usuario PySide6 (Maestro-Detalle y Diálogo Modal de Justificación)**
  - Implementar `src/ui/estilos.py`, `src/ui/modelos_tabla.py`, `src/ui/dialogos/dialogo_justificacion.py`, `src/ui/panel_detalle.py`, `src/ui/main_window.py`.
  - Doble clic en celda/fila con incidencia abre el diálogo modal de justificación con validación en caliente.
  - Pruebas de ViewModel y componentes UI en `tests/unit/test_ui.py`.
  - *Cubre:* RF-5, RF-11.

- [x] **T6: Empaquetado Windows con PyInstaller e Instalador Inno Setup**
  - Crear `src/main.py` como punto de entrada de la aplicación de escritorio PySide6.
  - Crear `build.spec` configurado para empaquetar PySide6, SQLite y esquemas sin consola.
  - Crear `installer.iss` configurado para compilar el instalador profesional en Windows con Inno Setup.
  - *Cubre:* Portabilidad y distribución ejecutable Windows 10/11 (RNF-2).

- [ ] **T7: Auditor de Asistencia y Persistencia de Justificaciones**
  - Implementar `src/core/auditor_asistencia.py` (cruce de horas reales con exoneraciones de nómina) y `src/db/repositorio_justificaciones.py` (CRUD con validación de motivo y reversión).
  - Pruebas unitarias en `tests/unit/test_auditor_asistencia.py` e integración en `tests/integration/test_repositorio_justificaciones.py`.
  - *Cubre:* RF-5, RF-6.

- [ ] **T8: Repositorios de Empleados, Marcajes y Configuración**
  - Implementar `src/db/repositorio_empleados.py`, `src/db/repositorio_marcajes.py` y `src/db/repositorio_config.py`.
  - Pruebas de integración en `tests/integration/test_repositorios.py`.
  - *Cubre:* RF-1, RF-8, RF-9, RF-10.

- [ ] **T9: Servicio de Importación Idempotente y Respaldo Automático**
  - Implementar `src/services/servicio_importador.py` (backup `.sqlite`, parseo de `AGL_001.TXT` e `INFO.XLS` con `INSERT OR IGNORE` y auto-registro de `en_no`).
  - Pruebas de integración en `tests/integration/test_servicio_importador.py`.
  - *Cubre:* RF-1, RF-9.

- [ ] **T10: Servicio Coordinador de Asistencia (Generación de DTOs para UI)**
  - Implementar `src/services/servicio_asistencia.py` (orquestación completa para generar los datos de la matriz mensual y detalle diario para la interfaz).
  - Pruebas de integración en `tests/integration/test_servicio_asistencia.py`.
  - *Cubre:* RF-3, RF-4, RF-6, RF-11.

- [ ] **T8: Servicio Coordinador de Asistencia (Generación de DTOs para UI)**
  - Implementar `src/services/servicio_asistencia.py` (orquestación completa para generar los datos de la matriz mensual y detalle diario para la interfaz).
  - Pruebas de integración en `tests/integration/test_servicio_asistencia.py`.
  - *Cubre:* RF-3, RF-4, RF-6, RF-11.

- [ ] **T9: Interfaz de Usuario PySide6 (Maestro-Detalle y Diálogo Modal de Justificación)**
  - Implementar `src/ui/estilos.py`, `src/ui/main_window.py`, componentes (`tabla_matriz.py`, `panel_detalle.py`) y diálogos modales (`dialogo_justificacion.py`, `dialogo_directorio.py`, `dialogo_configuracion.py`).
  - Validación visual y manual del flujo completo.
  - *Cubre:* RF-5, RF-7, RF-8, RF-9, RF-11.
