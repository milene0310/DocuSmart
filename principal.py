"""Punto de entrada principal de la aplicación de escritorio DocuSmart."""

import sys

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication

from configuracion.ajustes import (
    NOMBRE_APP,
    VERSION_APP,
    asegurar_directorios,
    cargar_configuracion,
)
from configuracion.idiomas import GestorIdiomas
from interfaz.ventana_principal import VentanaPrincipal, aplicar_tema


def ejecutar_aplicacion() -> int:
    """Inicializa configuración, traducciones, estilos y muestra la ventana principal."""
    asegurar_directorios()
    configuracion = cargar_configuracion()
    idiomas = GestorIdiomas(configuracion["idioma"])

    aplicacion = QApplication(sys.argv)
    aplicacion.setApplicationName(NOMBRE_APP)
    aplicacion.setApplicationVersion(VERSION_APP)
    aplicacion.setFont(QFont("Segoe UI", 10))

    aplicar_tema(aplicacion, configuracion["tema"])

    ventana = VentanaPrincipal(idiomas=idiomas, configuracion=configuracion)
    ventana.showMaximized()
    return aplicacion.exec()


if __name__ == "__main__":
    sys.exit(ejecutar_aplicacion())