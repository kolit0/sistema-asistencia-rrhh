"""Constantes de diseño corporativo y hojas de estilo QSS (AGENTS.md / RF-11)."""

# Paleta Corporativa Principal
COLOR_PRIMARIO = "#1E3A8A"
COLOR_PRIMARIO_HOVER = "#1E40AF"
COLOR_PRIMARIO_PRESIONADO = "#172554"
COLOR_FONDO_VENTANA = "#F8FAFC"
COLOR_SUPERFICIE = "#FFFFFF"
COLOR_TEXTO_TITULO = "#0F172A"
COLOR_TEXTO_CUERPO = "#334155"
COLOR_TEXTO_MUTED = "#64748B"
COLOR_BORDE_DEFAULT = "#E2E8F0"

# Codificación Semántica de Celdas según Estado de Auditoría (RF-11)
# Verde: Jornada normal cumplida
COLOR_REGULAR_FONDO = "#ECFDF5"
COLOR_REGULAR_TEXTO = "#065F46"
COLOR_REGULAR_BORDE = "#10B981"

# Azul Corporativo: Incidencia amparada / JUSTIFICADA
COLOR_JUSTIFICADO_FONDO = "#EFF6FF"
COLOR_JUSTIFICADO_TEXTO = "#1E3A8A"
COLOR_JUSTIFICADO_BORDE = "#3B82F6"

# Rojo: Incidencia confirmada / INJUSTIFICADA
COLOR_INJUSTIFICADO_FONDO = "#FEF2F2"
COLOR_INJUSTIFICADO_TEXTO = "#991B1B"
COLOR_INJUSTIFICADO_BORDE = "#EF4444"

# Ámbar / Naranja: Anomalía detectada PENDIENTE de auditoría
COLOR_PENDIENTE_FONDO = "#FFFBEB"
COLOR_PENDIENTE_TEXTO = "#92400E"
COLOR_PENDIENTE_BORDE = "#F59E0B"

# Gris Neutro: Fines de semana y feriados no laborables
COLOR_NO_LABORABLE_FONDO = "#F1F5F9"
COLOR_NO_LABORABLE_TEXTO = "#64748B"
COLOR_NO_LABORABLE_BORDE = "#CBD5E1"

# Hoja de estilo global empresarial (QSS)
ESTILO_GLOBAL_QSS = f"""
QMainWindow, QDialog {{
    background-color: {COLOR_FONDO_VENTANA};
    font-family: 'Segoe UI', Arial, sans-serif;
    color: {COLOR_TEXTO_CUERPO};
}}

QTableView {{
    background-color: {COLOR_SUPERFICIE};
    gridline-color: {COLOR_BORDE_DEFAULT};
    border: 1px solid {COLOR_BORDE_DEFAULT};
    border-radius: 4px;
    font-size: 11px;
    selection-background-color: #E2E8F0;
    selection-color: {COLOR_TEXTO_TITULO};
}}

QHeaderView::section {{
    background-color: {COLOR_PRIMARIO};
    color: #FFFFFF;
    font-weight: bold;
    font-size: 11px;
    padding: 6px 4px;
    border: 1px solid {COLOR_BORDE_DEFAULT};
}}

QPushButton {{
    background-color: {COLOR_PRIMARIO};
    color: #FFFFFF;
    border: none;
    border-radius: 4px;
    padding: 8px 16px;
    font-weight: 600;
    font-size: 12px;
}}

QPushButton:hover {{
    background-color: {COLOR_PRIMARIO_HOVER};
}}

QPushButton:pressed {{
    background-color: {COLOR_PRIMARIO_PRESIONADO};
}}

QPushButton:disabled {{
    background-color: #CBD5E1;
    color: #94A3B8;
}}

QPushButton#btn_peligro {{
    background-color: #EF4444;
}}

QPushButton#btn_peligro:hover {{
    background-color: #DC2626;
}}

QPushButton#btn_secundario {{
    background-color: #F1F5F9;
    color: {COLOR_TEXTO_CUERPO};
    border: 1px solid {COLOR_BORDE_DEFAULT};
}}

QPushButton#btn_secundario:hover {{
    background-color: #E2E8F0;
}}

QTextEdit, QLineEdit, QComboBox {{
    background-color: {COLOR_SUPERFICIE};
    border: 1px solid {COLOR_BORDE_DEFAULT};
    border-radius: 4px;
    padding: 6px;
    color: {COLOR_TEXTO_TITULO};
    font-size: 12px;
}}

QTextEdit:focus, QLineEdit:focus, QComboBox:focus {{
    border: 1.5px solid {COLOR_PRIMARIO};
}}

QGroupBox {{
    font-weight: bold;
    border: 1px solid {COLOR_BORDE_DEFAULT};
    border-radius: 6px;
    margin-top: 12px;
    background-color: {COLOR_SUPERFICIE};
    padding-top: 12px;
}}

QGroupBox::title {{
    subcontrol-origin: margin;
    subcontrol-position: top left;
    padding: 0 6px;
    color: {COLOR_PRIMARIO};
}}
"""
