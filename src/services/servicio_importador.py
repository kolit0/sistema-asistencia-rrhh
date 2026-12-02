"""Servicio de importación idempotente y respaldo automático (T9 / RF-1, RF-9)."""

import re
import shutil
import sqlite3
import struct
from datetime import datetime
from pathlib import Path
from typing import Any

import openpyxl

from src.core.models import CondicionEmpleado
from src.db.repositorio_empleados import RepositorioEmpleados
from src.db.repositorio_marcajes import RepositorioMarcajes


def respaldar_base_datos(ruta_db: Path | str) -> Path | None:
    """Crea una copia de seguridad timestamped de la base de datos SQLite antes de importar (RF-1).

    Genera: asistencia_backup_YYYYMMDD_HHMMSS.sqlite
    """
    path_origen = Path(ruta_db)
    if not path_origen.exists() or path_origen.stat().st_size == 0:
        return None

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    nombre_backup = f"asistencia_backup_{timestamp}.sqlite"
    ruta_backup = path_origen.parent / nombre_backup

    shutil.copy2(path_origen, ruta_backup)
    return ruta_backup


def _parsear_fecha_hora(cadena_raw: str) -> datetime | None:
    """Intenta parsear una cadena de fecha y hora bajo formatos habituales del terminal."""
    cadena = cadena_raw.strip()
    formatos = [
        "%Y/%m/%d %H:%M:%S",
        "%Y-%m-%d %H:%M:%S",
        "%Y/%m/%d %H:%M",
        "%Y-%m-%d %H:%M",
        "%d/%m/%Y %H:%M:%S",
        "%d-%m-%Y %H:%M:%S",
        "%d/%m/%Y %H:%M",
    ]
    for fmt in formatos:
        try:
            return datetime.strptime(cadena, fmt)
        except ValueError:
            continue
    return None


def importar_archivo_agl(
    ruta_archivo: Path | str,
    conexion: sqlite3.Connection,
) -> tuple[int, int, int]:
    """Lee e importa los registros de marcajes desde el archivo AGL_001.TXT (RF-1).

    Args:
        ruta_archivo: Ruta al archivo plano descargado del reloj facial.
        conexion: Conexión activa a la base de datos SQLite.

    Returns:
        Tupla con (total_leidos, nuevos_insertados, empleados_creados).
    """
    path_txt = Path(ruta_archivo)
    if not path_txt.exists():
        raise FileNotFoundError(f"No se encontró el archivo: {path_txt}")

    contenido = ""
    for encoding in ("utf-8-sig", "latin-1", "cp1252", "utf-8"):
        try:
            contenido = path_txt.read_text(encoding=encoding)
            break
        except UnicodeDecodeError:
            continue

    repo_empleados = RepositorioEmpleados(conexion)
    repo_marcajes = RepositorioMarcajes(conexion)

    lineas = contenido.splitlines()
    if not lineas:
        return (0, 0, 0)

    primera_linea = lineas[0]
    inicio_datos = 1 if "EnNo" in primera_linea or "DateTime" in primera_linea else 0

    marcajes_a_insertar: list[tuple[int, str, int]] = []
    empleados_existentes = {e.en_no for e in repo_empleados.listar_todos()}
    empleados_creados = 0
    total_leidos = 0

    for idx in range(inicio_datos, len(lineas)):
        linea = lineas[idx].strip()
        if not linea:
            continue

        partes = [p.strip() for p in linea.split("\t") if p.strip()]
        if len(partes) < 2:
            partes = linea.split()

        en_no: int | None = None
        nombre_detectado: str | None = None
        dt_detectado: datetime | None = None
        modo = 1

        if len(partes) >= 4:
            try:
                en_no = int(partes[2])
                nombre_detectado = partes[3] if len(partes) > 3 else None
                cadena_fecha = partes[-1]
                if len(partes) >= 2 and not any(
                    c in partes[-1] for c in (":", "/", "-")
                ):
                    cadena_fecha = f"{partes[-2]} {partes[-1]}"
                dt_detectado = _parsear_fecha_hora(cadena_fecha)
            except (ValueError, IndexError):
                pass

        if en_no is None or dt_detectado is None:
            for p in partes:
                if en_no is None and p.isdigit() and int(p) > 0:
                    en_no = int(p)
                elif dt_detectado is None:
                    parsed = _parsear_fecha_hora(p)
                    if parsed:
                        dt_detectado = parsed

        if en_no is not None and dt_detectado is not None:
            total_leidos += 1
            if en_no not in empleados_existentes:
                repo_empleados.obtener_o_crear(en_no, nombre_detectado)
                empleados_existentes.add(en_no)
                empleados_creados += 1

            fecha_iso = dt_detectado.strftime("%Y-%m-%d %H:%M:%S")
            marcajes_a_insertar.append((en_no, fecha_iso, modo))

    nuevos_insertados = repo_marcajes.insertar_masivo(marcajes_a_insertar)
    return (total_leidos, nuevos_insertados, empleados_creados)


def _extraer_de_biff8_xls(path_archivo: Path) -> dict[int, dict[str, Any]]:
    """Extrae personal directamente desde archivos binarios Excel 97-2004 (BIFF8 / OLE2 CFBF)."""
    try:
        raw = path_archivo.read_bytes()
    except OSError:
        return {}

    if not raw.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1") or len(raw) < 512:
        return {}

    try:
        sec_size = 1 << struct.unpack("<H", raw[30:32])[0]
        dir_first_sec = struct.unpack("<I", raw[48:52])[0]
        difat = [
            struct.unpack("<I", raw[76 + i * 4 : 80 + i * 4])[0]
            for i in range(109)
            if struct.unpack("<I", raw[76 + i * 4 : 80 + i * 4])[0] < 0xFFFFFFFC
        ]

        fat: list[int] = []
        for sec in difat:
            offset = 512 + sec * sec_size
            fat.extend(
                struct.unpack(f"<{sec_size // 4}I", raw[offset : offset + sec_size])
            )

        dir_stream = bytearray()
        sec = dir_first_sec
        while sec < 0xFFFFFFFC and sec < len(fat):
            offset = 512 + sec * sec_size
            dir_stream.extend(raw[offset : offset + sec_size])
            sec = fat[sec]

        wb_start_sec, wb_size = 0, 0
        for i in range(0, len(dir_stream), 128):
            entry = dir_stream[i : i + 128]
            name_len = struct.unpack("<H", entry[64:66])[0]
            if name_len > 0:
                name = (
                    entry[:name_len].decode("utf-16le", errors="ignore").rstrip("\x00")
                )
                if name.lower() in ("workbook", "book"):
                    wb_start_sec = struct.unpack("<I", entry[116:120])[0]
                    wb_size = struct.unpack("<I", entry[120:124])[0]
                    break

        if wb_size == 0:
            return {}

        wb_stream = bytearray()
        sec = wb_start_sec
        while sec < 0xFFFFFFFC and sec < len(fat) and len(wb_stream) < wb_size:
            offset = 512 + sec * sec_size
            wb_stream.extend(raw[offset : offset + sec_size])
            sec = fat[sec]

        wb_data = bytes(wb_stream[:wb_size])

        sheet_idx = -1
        sheet_data: dict[int, dict[int, dict[int, str]]] = {}
        pos = 0
        while pos + 4 <= len(wb_data):
            rec_id, rec_len = struct.unpack("<HH", wb_data[pos : pos + 4])
            rec_payload = wb_data[pos + 4 : pos + 4 + rec_len]
            if rec_id == 0x0809:  # BOF
                sheet_idx += 1
                sheet_data[sheet_idx] = {}
            elif rec_id == 0x0204 and sheet_idx >= 0 and len(rec_payload) >= 9:
                row, col, _xf, cch = struct.unpack("<HHHH", rec_payload[:8])
                grbit = rec_payload[8]
                is_16 = bool(grbit & 1)
                text_bytes = rec_payload[9 : 9 + (cch * 2 if is_16 else cch)]
                txt = text_bytes.decode(
                    "utf-16le" if is_16 else "latin-1", errors="ignore"
                ).strip()
                sheet_data[sheet_idx].setdefault(row, {})[col] = txt
            pos += 4 + rec_len

        personal: dict[int, dict[str, Any]] = {}
        for rows in sheet_data.values():
            for cols in rows.values():
                c0 = cols.get(0, "")
                c1 = cols.get(1, "")
                if c0.isdigit() and int(c0) > 0 and c1 and not c1.isdigit():
                    en_no = int(c0)
                    nombre = " ".join(c1.split()).strip()
                    if en_no not in personal or len(nombre) > len(
                        personal[en_no]["nombre"]
                    ):
                        personal[en_no] = {
                            "nombre": nombre,
                            "cedula": str(en_no),
                            "condicion": None,
                        }
        return personal
    except (struct.error, IndexError, ValueError, OSError):
        return {}


def _extraer_catalogo_personal(path_archivo: Path) -> dict[int, dict[str, Any]]:
    """Extrae información de personal soportando archivos estándar o multisección de Asia-Teco (ej. 10mon.xls)."""
    # 0. Soportar formato binario nativo Excel 97-2004 (.xls / BIFF8 / OLE2)
    personal_biff = _extraer_de_biff8_xls(path_archivo)
    if personal_biff:
        return personal_biff

    personal: dict[int, dict[str, Any]] = {}
    lineas: list[str] = []

    # 1. Intentar lectura como texto (frecuente en archivos exportados con extensión .xls que son CSV/TSV)
    for encoding in ("utf-8-sig", "latin-1", "cp1252", "utf-8"):
        try:
            contenido = path_archivo.read_text(encoding=encoding)
            lineas = [lin for lin in contenido.splitlines() if lin.strip()]
            if lineas:
                break
        except (UnicodeDecodeError, OSError):
            continue

    # 2. Si no produjo líneas o es XLSX nativo, intentar con openpyxl
    if not lineas and path_archivo.suffix.lower() in (".xlsx", ".xlsm"):
        try:
            wb = openpyxl.load_workbook(path_archivo, data_only=True)
            sheet = wb.active
            for r in sheet.iter_rows(values_only=True):
                lineas.append(",".join(str(c) if c is not None else "" for c in r))
        except (OSError, KeyError, ValueError, TypeError):
            pass

    if not lineas:
        return personal

    # 3. Intentar lectura tabular estructurada con encabezados explícitos primero
    for idx, linea in enumerate(lineas):
        delimitador = "," if "," in linea else "\t"
        cols = [c.strip().lower() for c in linea.split(delimitador)]

        idx_no = next(
            (
                i
                for i, c in enumerate(cols)
                if c in ("no", "no.", "enno", "en_no", "id", "userid", "user_id")
            ),
            None,
        )
        idx_nom = next(
            (
                i
                for i, c in enumerate(cols)
                if "name" in c or "nombre" in c or "empleado" in c
            ),
            None,
        )
        idx_ced = next(
            (
                i
                for i, c in enumerate(cols)
                if c
                in (
                    "cedula",
                    "cédula",
                    "ci",
                    "dni",
                    "identificacion",
                    "identificación",
                )
            ),
            None,
        )
        idx_cond = next(
            (i for i, c in enumerate(cols) if "condic" in c or "modalidad" in c),
            None,
        )

        if idx_no is not None and idx_nom is not None:
            for siguiente in lineas[idx + 1 :]:
                if any(
                    k in siguiente.lower()
                    for k in (
                        "attendance report",
                        "exceptionals",
                        "list of logs",
                        "shifts table",
                        "attendance summary",
                    )
                ):
                    break

                fil = [
                    f.strip()
                    for f in (
                        siguiente.split(",")
                        if "," in siguiente
                        else siguiente.split("\t")
                    )
                ]
                if idx_no < len(fil) and idx_nom < len(fil):
                    val_no = fil[idx_no]
                    if val_no.isdigit() and int(val_no) > 0:
                        en_no = int(val_no)
                        nombre = fil[idx_nom]
                        if (
                            nombre
                            and not nombre.isdigit()
                            and not nombre.lower().startswith("dept")
                        ):
                            cedula = (
                                fil[idx_ced].strip()
                                if (
                                    idx_ced is not None
                                    and idx_ced < len(fil)
                                    and fil[idx_ced].strip()
                                )
                                else str(en_no)
                            )
                            condicion = (
                                (
                                    CondicionEmpleado.EVENTUAL
                                    if "eventual" in fil[idx_cond].lower()
                                    else CondicionEmpleado.FIJO
                                )
                                if (
                                    idx_cond is not None
                                    and idx_cond < len(fil)
                                    and fil[idx_cond].strip()
                                )
                                else None
                            )
                            personal[en_no] = {
                                "nombre": nombre,
                                "cedula": cedula,
                                "condicion": condicion,
                            }

    # 4. Escaneo heurístico tolerante a multisecciones de Asia-Teco (ej. 10mon.xls en formato texto)
    palabras_bloqueadas = {
        "in",
        "out",
        "absence",
        "name",
        "nombre",
        "date",
        "regular",
        "special",
        "dept",
        "dept.",
        "dd/ww",
        "am",
        "pm",
        "ot",
    }

    for linea in lineas:
        linea_lower = linea.lower()

        # Patrón A: "No:,,7094932,,,,,,Name:,,Daniel"
        if "no:" in linea_lower and "name:" in linea_lower:
            m_no = re.search(r"no:\s*,*\s*(\d+)", linea, re.IGNORECASE)
            m_name = re.search(r"name:\s*,*\s*([^,]+)", linea, re.IGNORECASE)
            if m_no and m_name:
                en_no = int(m_no.group(1))
                nombre = m_name.group(1).strip()
                if en_no > 0 and nombre and not nombre.lower().startswith("dept"):
                    if en_no not in personal:
                        personal[en_no] = {
                            "nombre": nombre,
                            "cedula": str(en_no),
                            "condicion": None,
                        }
                    continue

        # Patrón B: Bloques tipo "Dept.,...Name,karlys...Date,...No.,29856160"
        if "name" in linea_lower and "no." in linea_lower:
            trozos_name = re.findall(r"name\s*,\s*([^,]+)", linea, re.IGNORECASE)
            trozos_no = re.findall(r"no\.\s*,\s*(\d+)", linea, re.IGNORECASE)
            for n_str, num_str in zip(trozos_name, trozos_no):
                if num_str.isdigit() and int(num_str) > 0:
                    en_no = int(num_str)
                    nombre = n_str.strip()
                    if (
                        nombre
                        and not nombre.lower().startswith("dept")
                        and en_no not in personal
                    ):
                        personal[en_no] = {
                            "nombre": nombre,
                            "cedula": str(en_no),
                            "condicion": None,
                        }
            if personal:
                continue

        # Patrón C: Fila tipo "No.,Name,Department..." -> "1,Jovito ,,..." o "7094932,Daniel ,,..."
        partes = [p.strip() for p in linea.split(",") if p.strip()]
        if len(partes) < 2:
            partes = [p.strip() for p in linea.split("\t") if p.strip()]

        if len(partes) >= 2:
            c0 = partes[0]
            c1 = partes[1]
            if (
                c0.isdigit()
                and int(c0) > 0
                and c1
                and not any(c1.lower().startswith(b) for b in palabras_bloqueadas)
                and not c1.isdigit()
            ):
                en_no = int(c0)
                nombre = c1
                if en_no not in personal:
                    personal[en_no] = {
                        "nombre": nombre,
                        "cedula": str(en_no),
                        "condicion": None,
                    }
                elif len(nombre) > len(personal[en_no]["nombre"]):
                    personal[en_no]["nombre"] = nombre

    return personal


def importar_archivo_info(
    ruta_archivo: Path | str,
    conexion: sqlite3.Connection,
) -> tuple[int, int]:
    """Importa o sincroniza el personal desde archivos INFO.XLS, 10mon.xls o similares (RF-9).

    Args:
        ruta_archivo: Ruta al archivo exportado del reloj biométrico.
        conexion: Conexión SQLite activa.

    Returns:
        Tupla con (total_empleados_procesados, total_actualizados).
    """
    path_archivo = Path(ruta_archivo)
    if not path_archivo.exists():
        raise FileNotFoundError(f"No se encontró el archivo: {path_archivo}")

    repo_empleados = RepositorioEmpleados(conexion)
    catalogo = _extraer_catalogo_personal(path_archivo)

    if not catalogo:
        raise ValueError(
            "El archivo no contiene un formato compatible con el catálogo de personal (10mon.xls / INFO.XLS)."
        )

    procesados = 0
    actualizados = 0

    for en_no, datos in catalogo.items():
        emp = repo_empleados.obtener_por_enno(en_no)
        nombre_limpio = " ".join(datos["nombre"].split()).strip()
        cedula_val = datos.get("cedula") or str(en_no)
        condicion_archivo = datos.get("condicion")

        if emp is None:
            repo_empleados.obtener_o_crear(
                en_no=en_no,
                nombre_por_defecto=nombre_limpio,
                cedula=cedula_val,
                condicion=condicion_archivo or CondicionEmpleado.FIJO,
            )
        else:
            # Preservar siempre el estado activo/inactivo y condición laboral configurados por RRHH
            repo_empleados.actualizar(
                empleado_id=emp.id,  # type: ignore[arg-type]
                nombre_completo=nombre_limpio or emp.nombre_completo,
                cedula=cedula_val or emp.cedula or str(en_no),
                condicion=condicion_archivo
                if condicion_archivo is not None
                else emp.condicion,
                activo=emp.activo,
            )
        procesados += 1
        actualizados += 1

    return (procesados, actualizados)
