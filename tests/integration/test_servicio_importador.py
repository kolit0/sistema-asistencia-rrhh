"""Pruebas de integración para el servicio de importación y respaldos (T9 / RF-1, RF-9)."""

import sqlite3
from pathlib import Path

from src.db.repositorio_empleados import RepositorioEmpleados
from src.services.servicio_importador import (
    importar_archivo_agl,
    importar_archivo_info,
    respaldar_base_datos,
)


def test_respaldo_base_datos(tmp_path: Path) -> None:
    """Verifica la generación de copias de seguridad de la base de datos."""
    db_file = tmp_path / "asistencia.sqlite"
    db_file.write_text("dummy database content")

    backup = respaldar_base_datos(db_file)
    assert backup is not None
    assert backup.exists()
    assert "asistencia_backup_" in backup.name
    assert backup.read_text() == "dummy database content"


def test_importar_archivo_agl_sintetico(
    db_memoria: sqlite3.Connection, tmp_path: Path
) -> None:
    """Verifica el parseo e inserción de marcajes AGL con auto-registro de empleados."""
    archivo_agl = tmp_path / "AGL_TEST.TXT"
    contenido = (
        "No\tTMNo\tEnNo\tName\tGMNo\tType\tAction\tDateTime\n"
        "1\t1\t101\tCarlos Gomez\t1\t37\t14\t2026/10/05 08:00:15\n"
        "2\t1\t101\tCarlos Gomez\t1\t37\t14\t2026/10/05 17:02:00\n"
        "3\t1\t102\tMaria Perez\t1\t37\t14\t2026/10/05 08:25:30\n"
        "4\t1\t102\tMaria Perez\t1\t37\t14\t2026/10/05 17:00:10\n"
    )
    archivo_agl.write_text(contenido, encoding="utf-8")

    total_leidos, nuevos, creados = importar_archivo_agl(archivo_agl, db_memoria)
    assert total_leidos == 4
    assert nuevos == 4
    assert creados == 2

    repo_emp = RepositorioEmpleados(db_memoria)
    empleados = repo_emp.listar_todos()
    assert len(empleados) == 2
    assert {e.en_no for e in empleados} == {101, 102}

    # Segunda importación idempotente
    total_leidos_2, nuevos_2, creados_2 = importar_archivo_agl(archivo_agl, db_memoria)
    assert total_leidos_2 == 4
    assert nuevos_2 == 0  # No duplicó registros
    assert creados_2 == 0


def test_importar_archivo_info_csv_o_excel(
    db_memoria: sqlite3.Connection, tmp_path: Path
) -> None:
    """Verifica la sincronización de personal desde un archivo tabular INFO."""
    archivo_info = tmp_path / "INFO.CSV"
    contenido = (
        "EnNo,Name,Cedula,Condicion\n"
        "101,CARLOS GOMEZ,V-11111111,Fijo\n"
        "102,MARIA PEREZ,V-22222222,Eventual\n"
    )
    archivo_info.write_text(contenido, encoding="utf-8")

    procesados, actualizados = importar_archivo_info(archivo_info, db_memoria)
    assert procesados == 2
    assert actualizados == 2

    repo_emp = RepositorioEmpleados(db_memoria)
    emp1 = repo_emp.obtener_por_enno(101)
    assert emp1 is not None
    assert emp1.cedula == "V-11111111"
    assert emp1.nombre_completo == "CARLOS GOMEZ"

    emp2 = repo_emp.obtener_por_enno(102)
    assert emp2 is not None
    assert emp2.condicion.value == "Eventual"


def test_importar_archivo_10mon_xls_formato_multiseccion(
    db_memoria: sqlite3.Connection, tmp_path: Path
) -> None:
    """Verifica que el parser procese archivos multisección del terminal Asia-Teco (10mon.xls)."""
    archivo_10mon = tmp_path / "10mon.xls"
    contenido = (
        "Attendance Report,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,\n"
        "Duration:,,,2026/10/01 ~ 10/31,,,,,,,,,,,,Printed :,,,2026/11/15,,,,,,,,,,,,,,,,,,,,,,,,,\n"
        "Dept.,,,,,,,,Name,karlys ,,,,,,Dept.,,,,,,,,Name,Milagro,,,,,,Dept.,,,,,,,,Name,EULISMA,,,,\n"
        "Date,2026/10/01 ~ 10/31,,,,,,,No.,29856160,,,,,,Date,2026/10/01 ~ 10/31,,,,,,,No.,30190891,,,,,,Date,2026/10/01 ~ 10/31,,,,,,,No.,30987970,,,,\n"
        "Shifts Table,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,\n"
        'Date:,2026/10/01 ~ 10/31,,,,,,,,,,,,,,,,"Special: 25-Leave, 26-Business Trip, Space-Holiday",,,,,,,,,,,,,,,,\n'
        "No.,Name,Department,1.0,2.0,3.0,4.0\n"
        "1,Jovito ,,1,1,,\n"
        "7094932,Daniel ,,1,1,,\n"
        "14380662,Vanessa,,1,1,,\n"
        "30987970,EULISMA,,1,1,,\n"
    )
    archivo_10mon.write_text(contenido, encoding="utf-8")

    procesados, actualizados = importar_archivo_info(archivo_10mon, db_memoria)
    assert procesados >= 4
    assert actualizados >= 4

    repo_emp = RepositorioEmpleados(db_memoria)
    emp_jovito = repo_emp.obtener_por_enno(1)
    assert emp_jovito is not None
    assert emp_jovito.nombre_completo == "Jovito"

    emp_vanessa = repo_emp.obtener_por_enno(14380662)
    assert emp_vanessa is not None
    assert emp_vanessa.nombre_completo == "Vanessa"

    emp_eulisma = repo_emp.obtener_por_enno(30987970)
    assert emp_eulisma is not None
    assert emp_eulisma.nombre_completo == "EULISMA"


def test_importar_agl_e_info_no_reactivan_empleados_inactivos(
    db_memoria: sqlite3.Connection, tmp_path: Path
) -> None:
    """Verifica que cargar AGL_001.TXT e INFO.XLS jamás reactive a empleados marcados como Inactivos."""
    from src.core.models import CondicionEmpleado

    repo_emp = RepositorioEmpleados(db_memoria)
    emp = repo_emp.obtener_o_crear(
        en_no=101,
        nombre_por_defecto="CARLOS RETIRO",
        condicion=CondicionEmpleado.EVENTUAL,
    )
    repo_emp.actualizar(
        empleado_id=emp.id,  # type: ignore[arg-type]
        nombre_completo=emp.nombre_completo,
        cedula=emp.cedula,
        condicion=CondicionEmpleado.EVENTUAL,
        activo=False,
    )

    # 1. Importar AGL_001.TXT que trae marcajes del empleado 101
    archivo_agl = tmp_path / "AGL_INACTIVO.TXT"
    archivo_agl.write_text(
        "No\tTMNo\tEnNo\tName\tGMNo\tType\tAction\tDateTime\n"
        "1\t1\t101\tCarlos Retiro\t1\t37\t14\t2026/11/02 08:00:00\n"
        "2\t1\t101\tCarlos Retiro\t1\t37\t14\t2026/11/02 17:00:00\n",
        encoding="utf-8",
    )
    total_leidos, nuevos, creados = importar_archivo_agl(archivo_agl, db_memoria)
    assert total_leidos == 2
    assert nuevos == 2
    assert creados == 0

    emp_post_agl = repo_emp.obtener_por_enno(101)
    assert emp_post_agl is not None
    assert emp_post_agl.activo is False
    assert emp_post_agl.condicion == CondicionEmpleado.EVENTUAL

    # 2. Importar INFO sin columna Condicion tampoco reactiva ni pisa su condición Eventual
    archivo_info = tmp_path / "INFO_SIN_COND.CSV"
    archivo_info.write_text(
        "EnNo,Name\n101,CARLOS RETIRO ACTUALIZADO\n", encoding="utf-8"
    )
    importar_archivo_info(archivo_info, db_memoria)

    emp_post_info = repo_emp.obtener_por_enno(101)
    assert emp_post_info is not None
    assert emp_post_info.activo is False
    assert emp_post_info.condicion == CondicionEmpleado.EVENTUAL
    assert emp_post_info.nombre_completo == "CARLOS RETIRO ACTUALIZADO"
