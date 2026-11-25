# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path

block_cipher = None

PROYECTO_DIR = Path(SPECPATH).resolve()

a = Analysis(
    ["src/main.py"],
    pathex=[str(PROYECTO_DIR)],
    binaries=[],
    datas=[
        ("src/db/schema.sql", "src/db"),
    ],
    hiddenimports=[
        "PySide6.QtCore",
        "PySide6.QtGui",
        "PySide6.QtWidgets",
        "openpyxl",
        "openpyxl.cell",
        "openpyxl.styles",
        "openpyxl.utils",
        "sqlite3",
        "src.core.models",
        "src.core.antirebote",
        "src.core.calculadora",
        "src.core.detector_incidencias",
        "src.db.connection",
        "src.db.migraciones",
        "src.db.repositorio_empleados",
        "src.db.repositorio_marcajes",
        "src.db.repositorio_justificaciones",
        "src.db.repositorio_config",
        "src.services.servicio_asistencia",
        "src.services.servicio_importador",
        "src.services.servicio_exportador_excel",
        "src.ui.estilos",
        "src.ui.modelos_tabla",
        "src.ui.panel_detalle",
        "src.ui.main_window",
        "src.ui.dialogos.dialogo_justificacion",
        "src.ui.dialogos.dialogo_directorio",
        "src.ui.dialogos.dialogo_configuracion",
        "src.ui.dialogos.dialogo_purga",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "tkinter",
        "matplotlib",
        "scipy",
        "IPython",
        "unittest",
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="S500-Asistencia",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="S500-Asistencia",
)
