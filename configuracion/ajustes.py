"""Configuración central, rutas locales y preferencias persistentes de DocuSmart."""

import json
import shutil
import sys
from pathlib import Path

NOMBRE_APP = "DocuSmart"
VERSION_APP = "1.0.0"
IDIOMA_POR_DEFECTO = "es"
IDIOMAS_SOPORTADOS = ("es", "en", "pt", "it")
TEMA_POR_DEFECTO = "claro"
TEMAS_SOPORTADOS = ("claro", "oscuro")


def obtener_ruta_recursos() -> Path:
    """Devuelve la carpeta raíz de recursos del proyecto (compatible con PyInstaller)."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent.parent


def obtener_ruta_datos() -> Path:
    """Devuelve la carpeta base donde se almacenan los datos locales de usuario."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / "datos_locales"
    return Path(__file__).resolve().parent.parent / "datos_locales"


RUTA_PROYECTO = obtener_ruta_recursos()
RUTA_TRADUCCIONES = RUTA_PROYECTO / "traducciones"
RUTA_ESTILOS = RUTA_PROYECTO / "interfaz" / "estilos"
RUTA_TEMA_CLARO = RUTA_ESTILOS / "tema_claro.qss"
RUTA_TEMA_OSCURO = RUTA_ESTILOS / "tema_oscuro.qss"
RUTA_ICONOS = RUTA_PROYECTO / "recursos" / "iconos"

RUTA_DATOS_LOCALES = obtener_ruta_datos()
RUTA_DIR_BASE_DATOS = RUTA_DATOS_LOCALES / "base_datos"
RUTA_BASE_DATOS = RUTA_DIR_BASE_DATOS / "docusmart.db"
RUTA_DOCUMENTOS = RUTA_DATOS_LOCALES / "documentos"
RUTA_EXPORTACIONES = RUTA_DATOS_LOCALES / "exportaciones"
RUTA_RESPALDOS = RUTA_DATOS_LOCALES / "respaldos"
RUTA_ARCHIVO_CONFIG = RUTA_DATOS_LOCALES / "configuracion.json"


def obtener_ruta_tema(tema: str) -> Path:
    """Devuelve la ruta del archivo QSS correspondiente al tema solicitado."""
    if tema == "oscuro":
        return RUTA_TEMA_OSCURO
    return RUTA_TEMA_CLARO


def asegurar_directorios() -> None:
    """Crea la estructura de carpetas locales si todavía no existe."""
    carpetas = (
        RUTA_DATOS_LOCALES,
        RUTA_DIR_BASE_DATOS,
        RUTA_DOCUMENTOS,
        RUTA_EXPORTACIONES,
        RUTA_RESPALDOS,
    )
    for carpeta in carpetas:
        carpeta.mkdir(parents=True, exist_ok=True)


def detectar_tesseract() -> str:
    """Busca la ruta de tesseract.exe en el PATH o en la instalación estándar de Windows."""
    ruta_path = shutil.which("tesseract")
    if ruta_path:
        return ruta_path

    ruta_defecto = Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe")
    if ruta_defecto.exists():
        return str(ruta_defecto)

    return ""


def cargar_configuracion() -> dict[str, str]:
    """Carga las preferencias locales desde JSON con valores seguros por defecto."""
    valores_defecto = {
        "idioma": IDIOMA_POR_DEFECTO,
        "tema": TEMA_POR_DEFECTO,
        "ruta_tesseract": detectar_tesseract(),
    }

    if not RUTA_ARCHIVO_CONFIG.exists():
        return valores_defecto

    try:
        contenido = json.loads(RUTA_ARCHIVO_CONFIG.read_text(encoding="utf-8"))
        if isinstance(contenido, dict):
            idioma = str(contenido.get("idioma", IDIOMA_POR_DEFECTO))
            tema = str(contenido.get("tema", TEMA_POR_DEFECTO))
            ruta_tess = str(contenido.get("ruta_tesseract", "")).strip()
            return {
                "idioma": idioma if idioma in IDIOMAS_SOPORTADOS else IDIOMA_POR_DEFECTO,
                "tema": tema if tema in TEMAS_SOPORTADOS else TEMA_POR_DEFECTO,
                "ruta_tesseract": ruta_tess or detectar_tesseract(),
            }
    except (OSError, json.JSONDecodeError):
        pass

    return valores_defecto


def guardar_configuracion(configuracion: dict[str, str]) -> None:
    """Guarda las preferencias locales del usuario en disco."""
    asegurar_directorios()
    RUTA_ARCHIVO_CONFIG.write_text(
        json.dumps(configuracion, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )