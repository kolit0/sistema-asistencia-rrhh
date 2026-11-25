"""Punto de entrada principal de la aplicación S500-Asistencia."""

import contextlib
import shutil
import subprocess
import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

from src.db.connection import obtener_conexion
from src.db.migraciones import inicializar_base_datos
from src.ui.main_window import VentanaPrincipal


def main() -> int:
    """Inicializa la aplicación PySide6, la persistencia SQLite y muestra la ventana principal."""
    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)

    app.setApplicationName("S500-Asistencia")
    app.setOrganizationName("ControlAsistencia")

    if getattr(sys, "frozen", False):
        directorio_base = Path(sys.executable).parent
        # Ocultar carpeta interna de PyInstaller para una distribución limpia
        with contextlib.suppress(OSError, subprocess.SubprocessError):
            dir_internal = directorio_base / "_internal"
            if dir_internal.exists():
                subprocess.run(
                    ["attrib", "+h", str(dir_internal)],
                    check=False,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
    else:
        directorio_base = Path.cwd()

    carpeta_datos = (directorio_base / "data").resolve()
    carpeta_datos.mkdir(parents=True, exist_ok=True)

    ruta_db_raiz = directorio_base / "asistencia.sqlite"
    ruta_db = (carpeta_datos / "asistencia.sqlite").resolve()

    # Migración automática si existía la base de datos previa en la raíz
    if ruta_db_raiz.exists() and not ruta_db.exists():
        with contextlib.suppress(OSError):
            shutil.move(str(ruta_db_raiz), str(ruta_db))

    # Mover cualquier respaldo o diario SQLite previo de la raíz a data/
    for archivo_sqlite in directorio_base.glob("asistencia*.sqlite*"):
        if archivo_sqlite.is_file() and archivo_sqlite.parent != carpeta_datos:
            with contextlib.suppress(OSError):
                shutil.move(
                    str(archivo_sqlite), str(carpeta_datos / archivo_sqlite.name)
                )

    conexion = obtener_conexion(ruta_db)
    inicializar_base_datos(conexion)

    ventana = VentanaPrincipal(conexion=conexion, ruta_db=ruta_db)
    ventana.show()

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
