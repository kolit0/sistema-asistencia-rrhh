# Spec 001 — Motor de Auditoría y Justificación de Incidencias Biométricas

## Contexto y objetivo
Los reportes del terminal biométrico S500CD presentan errores por omisiones de marcaje y desfases de reloj (RTC). Esta aplicación procesará el historial maestro (`AGL_001.TXT`), filtrará errores (rebotes), calculará horas exactas e identificará incidencias (Retardos, Salidas Anticipadas, Ausencias). Como valor añadido crítico, permitirá al departamento de RRHH auditar dichas incidencias y registrar si el empleado presentó un justificativo válido o no, exportando un reporte final a Excel apto para deducciones de nómina.

## Usuarios / actores
- **Analista de Recursos Humanos:** Importa archivos, revisa incidencias, carga justificativos manuales y exporta a Excel.

## Historias de usuario
- **H1:** Como Analista de RRHH, quiero importar `AGL_001.TXT` a una base de datos local SQLite para consolidar el historial sin duplicados.
- **H2:** Como Analista de RRHH, quiero filtrar los datos por Mes/Año para ver un resumen mensual y el detalle diario de cada empleado.
- **H3:** Como Analista de RRHH, quiero que el sistema detecte y clasifique automáticamente los retardos y salidas anticipadas.
- **H4:** Como Analista de RRHH, quiero poder seleccionar una incidencia diaria y marcarla como "Justificada (Ingresar Motivo)" o "Injustificada (No trajo justificativo)", para que el reporte de nómina refleje si procede un descuento.
- **H5:** Como Analista de RRHH, quiero exportar la vista mensual (incluyendo los motivos de justificación) a un archivo Excel (`.xlsx`).

## Requisitos funcionales (criterios de aceptación en EARS)
- **RF-1 (Importación):** CUANDO el usuario seleccione un archivo `AGL_*.TXT`, EL SISTEMA lo guardará en SQLite evitando duplicados exactos por `(EnNo, DateTime)`.
- **RF-2 (Anti-Rebote):** SI existen marcajes consecutivos en un lapso <= 5 minutos, ENTONCES EL SISTEMA conservará solo el primero como válido.
- **RF-3 (Cálculo Diario):** CUANDO haya >= 2 marcajes en un día, EL SISTEMA tomará el mínimo como Entrada y el máximo como Salida, calculando las horas brutas.
- **RF-4 (Detección de Incidencias):** MIENTRAS se evalúa una jornada, EL SISTEMA marcará automáticamente:
  - `RETARDO`: SI Entrada > hora oficial + tolerancia (ej. 08:10).
  - `SALIDA_ANTICIPADA`: SI Salida < hora oficial (16:55 Lu-Ju).
  - `INASISTENCIA` / `HUERFANO`: SI hay 0 o 1 marcaje en día hábil.
- **RF-5 (Gestión de Justificativos):** CUANDO el usuario haga clic derecho (o doble clic) sobre una incidencia en la tabla, EL SISTEMA mostrará un diálogo permitiendo elegir el Estado (`Justificado`, `Injustificado`) y un campo de texto para el `Motivo`.
- **RF-6 (Persistencia de Justificativos):** CUANDO se guarde un justificativo, EL SISTEMA lo almacenará en la base de datos asociado al empleado y la fecha, sin alterar los marcajes biométricos originales. Las incidencias "Justificadas" no deben contabilizarse como penalizaciones en el conteo total del mes.
- **RF-7 (Exportación Excel):** CUANDO se exporte el mes, EL SISTEMA generará un `.xlsx` donde la hoja de detalle incluya columnas explícitas de "Estado de Incidencia" y "Motivo de Justificación".

## Requisitos no funcionales
- Rendimiento: Cambio de mes o guardado de un justificativo en < 200 ms.
- Portabilidad: Ejecutable `.exe` nativo de Windows (PyInstaller + Inno Setup).
- UI: PySide6. Uso de colores semánticos (Rojo: Injustificado/Falta; Azul/Gris: Justificado con motivo; Verde: Jornada normal).

## Casos límite
- Cambiar el estado de un justificativo varias veces (debe hacer UPDATE en la base de datos, no duplicar).
- Exportar un mes que tiene justificaciones a medias.

## Criterios de finalización
- 100% de cobertura de tests en Lógica de Negocio y Base de Datos (incluyendo el CRUD de justificativos).
- UI funcional validada manualmente cargando datos reales.