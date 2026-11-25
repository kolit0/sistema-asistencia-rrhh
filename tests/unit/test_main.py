"""Pruebas unitarias para el punto de entrada principal (src/main.py)."""

import os
from unittest.mock import MagicMock, patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"

from src.main import main


def test_main_inicializacion() -> None:
    """Verifica que main() configure la aplicación y muestre la ventana principal."""
    with (
        patch("src.main.VentanaPrincipal") as mock_ventana_cls,
        patch("PySide6.QtWidgets.QApplication.exec", return_value=0) as mock_exec,
    ):
        mock_instancia = MagicMock()
        mock_ventana_cls.return_value = mock_instancia

        codigo_salida = main()

        assert codigo_salida == 0
        mock_ventana_cls.assert_called_once()
        mock_instancia.show.assert_called_once()
        mock_exec.assert_called_once()
