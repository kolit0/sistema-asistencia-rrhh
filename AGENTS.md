# AGENTS.md — Sistema de Control de Asistencia e Incidencias Biométricas (S500-Attendant)

## Proyecto
Aplicación de escritorio empresarial para Windows (offline-first) que importa, normaliza, almacena y audita los registros crudos del escáner facial Asia-Teco S500CD (`AGL_001.TXT` e `INFO.XLS`). Calcula asistencias, horas trabajadas e incidencias mensuales (retardos, salidas anticipadas, marcajes huérfanos). Además, incluye un **Módulo de Justificativos** que permite al personal de RRHH auditar cada incidencia y registrar si fue amparada (con motivo) o si fue injustificada, exportando finalmente reportes ejecutivos en Excel.
Arquitectura en capas: Dominio/Lógica pura (`src/core/`), Persistencia SQLite (`src/db/`), Servicios (`src/services/`), e Interfaz Gráfica en PySide6 (`src/ui/`).

## Comandos
- Ejecutar aplicación: `python -m src.main`
- Tests unitarios y de integración: `pytest -v --tb=short`
- Cobertura de tests: `pytest --cov=src tests/`
- Lint y formato: `ruff check . && ruff format --check .`
- Empaquetar binario Windows: `pyinstaller build.spec --clean --noconfirm`
- Compilar instalador Windows: `iscc installer.iss`

## Estilo y convenciones
- **Lenguaje:** Python 3.12+ con anotaciones de tipos estrictas (`typing`, `dataclasses`).
- **Convenciones de nombres:** `snake_case` para variables/funciones; `PascalCase` para clases.
- **Idioma:** Código fuente, variables, comentarios, commits y UI estrictamente en **español técnico profesional**.
- **Diseño UI:** Estilo empresarial sobrio (`#1E3A8A`, `#F8FAFC`). Las incidencias justificadas deben cambiar a un color neutro/informativo (ej. Azul), mientras que las injustificadas deben resaltar (Rojo/Ámbar).

## Reglas
- Lee `docs/constitution.md` y la especificación activa (`specs/001-mvp-asistencia/spec.md`) antes de codificar.
- **Separación estricta UI / Lógica:** Ninguna clase en `src/ui/` puede contener SQL directo ni fórmulas de cálculo. Toda la lógica reside en `src/core/`.
- **Inmutabilidad del dato crudo:** Las justificaciones manuales ingresadas por RRHH deben guardarse en una tabla de SQLite separada (ej. `justificaciones`) vinculada por `(empleado_id, fecha)`. **Jamás** se debe alterar o eliminar un registro importado del archivo `AGL_001.TXT`.
- **Límites:** NO agregues dependencias externas fuera de `PySide6`, `pandas`, `openpyxl`, `pytest` y `pyinstaller`. Ejecuta únicamente la tarea indicada en el prompt activo y detente.

## Al terminar cualquier tarea
- Ejecutar `pytest -v --tb=short` y `ruff check .`. El 100% de los tests deben pasar en verde sin errores de linting.