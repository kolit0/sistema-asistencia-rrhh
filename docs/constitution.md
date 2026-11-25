# Constitución del Sistema S500-Attendant
1. Inmutabilidad del Dato Crudo: Los registros de AGL_001.TXT jamás se alteran ni eliminan; justificaciones van en tabla relacional separada.
2. Separación Estricta UI / Lógica: Cero SQL y cero cálculos en src/ui/; toda regla de negocio reside en src/core/.
3. Persistencia Relacional Estricta: SQLite normalizado con integridad referencial, tipos estrictos y unicidad por (empleado_id, fecha).
4. Testing Riguroso con Pytest: Cobertura total de pruebas unitarias/integración en src/core y src/db; 100% de tests en verde sin excepción.
5. Simplicidad y Enfoque Offline-First: Operación 100% local, predecible y de respuesta inmediata (<200 ms), sin sobreingeniería ni nube.
6. Límites Tecnológicos y Tipado Fuerte: Uso exclusivo del stack aprobado (Python 3.12+, typing estricto, dataclasses) y ruff para calidad.

