PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;

-- 1. Catálogo maestro de personal
CREATE TABLE IF NOT EXISTS empleados (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    en_no INTEGER UNIQUE NOT NULL,
    cedula TEXT UNIQUE,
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
    fecha_hora TEXT NOT NULL,
    modo INTEGER DEFAULT 1,
    creado_en TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(en_no, fecha_hora),
    FOREIGN KEY (en_no) REFERENCES empleados(en_no) ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS idx_marcajes_enno_fecha ON marcajes_crudos(en_no, fecha_hora);

-- 3. Tabla de Justificaciones y Amparos de RRHH
CREATE TABLE IF NOT EXISTS justificaciones (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    empleado_id INTEGER NOT NULL,
    fecha TEXT NOT NULL,
    estado TEXT NOT NULL CHECK(estado IN ('JUSTIFICADO', 'INJUSTIFICADO', 'OBSOLETO')),
    motivo TEXT NOT NULL,
    creado_en TEXT DEFAULT CURRENT_TIMESTAMP,
    actualizado_en TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(empleado_id, fecha),
    FOREIGN KEY (empleado_id) REFERENCES empleados(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_justificaciones_emp_fecha ON justificaciones(empleado_id, fecha);

-- 4. Catálogo de días festivos y asuetos de la empresa
CREATE TABLE IF NOT EXISTS feriados (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha TEXT UNIQUE NOT NULL,
    descripcion TEXT NOT NULL
);

-- 5. Parámetros de configuración de jornada laboral
CREATE TABLE IF NOT EXISTS configuracion_jornada (
    clave TEXT PRIMARY KEY,
    valor TEXT NOT NULL
);

