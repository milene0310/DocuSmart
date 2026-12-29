"""Script de verificación integral del entorno y dependencias de DocuSmart."""

import io
import shutil
import sqlite3
import struct
import sys
from pathlib import Path


def verificar_python() -> str:
    """Comprueba la versión y arquitectura de 64 bits de Python."""
    arquitectura = struct.calcsize("P") * 8
    version = sys.version.split()[0]
    if arquitectura != 64:
        raise RuntimeError(f"Se esperaba Python de 64 bits, se detectó {arquitectura} bits.")
    return f"{version} ({arquitectura} bits)"


def verificar_sqlite() -> str:
    """Comprueba el funcionamiento básico de SQLite en memoria."""
    conexion = sqlite3.connect(":memory:")
    try:
        cursor = conexion.cursor()
        cursor.execute("CREATE TABLE prueba (id INTEGER PRIMARY KEY, nombre TEXT)")
        cursor.execute("INSERT INTO prueba (nombre) VALUES (?)", ("DocuSmart",))
        fila = cursor.execute("SELECT nombre FROM prueba WHERE id = 1").fetchone()
        if not fila or fila[0] != "DocuSmart":
            raise RuntimeError("No se pudo leer el registro de prueba en SQLite.")
        return sqlite3.sqlite_version
    finally:
        conexion.close()


def verificar_opencv_y_pillow() -> str:
    """Comprueba importación y operaciones básicas de OpenCV, NumPy y Pillow."""
    import cv2
    import numpy as np
    import PIL
    from PIL import Image

    matriz = np.zeros((32, 32, 3), dtype=np.uint8)
    gris = cv2.cvtColor(matriz, cv2.COLOR_BGR2GRAY)
    imagen = Image.fromarray(gris)
    if imagen.size != (32, 32):
        raise RuntimeError("Error en conversión de imagen entre OpenCV y Pillow.")
    return f"OpenCV {cv2.__version__} | NumPy {np.__version__} | Pillow {PIL.__version__}"


def verificar_pyside6() -> str:
    """Comprueba PySide6 y su coexistencia con OpenCV en el mismo proceso."""
    import PySide6
    from PySide6.QtWidgets import QApplication

    aplicacion = QApplication.instance() or QApplication([])
    if aplicacion is None:
        raise RuntimeError("No se pudo inicializar QApplication de PySide6.")
    return f"PySide6 {PySide6.__version__}"


def verificar_tesseract() -> tuple[str, list[str]]:
    """Comprueba acceso a Tesseract OCR y disponibilidad del idioma español."""
    import pytesseract

    ruta_ejecutable = shutil.which("tesseract")
    if not ruta_ejecutable:
        ruta_defecto = Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe")
        if ruta_defecto.exists():
            pytesseract.pytesseract.tesseract_cmd = str(ruta_defecto)
            ruta_ejecutable = str(ruta_defecto)
        else:
            raise FileNotFoundError("No se encontró tesseract.exe en el PATH ni en Program Files.")

    version = str(pytesseract.get_tesseract_version()).splitlines()[0]
    idiomas = pytesseract.get_languages(config="")
    if "spa" not in idiomas:
        raise RuntimeError(f"Falta el idioma 'spa' en Tesseract. Idiomas detectados: {idiomas}")
    return f"{version} ({ruta_ejecutable})", idiomas


def verificar_flujo_pdf_y_ocr() -> tuple[str, bool, str]:
    """Ejecuta un flujo completo: ReportLab -> PyMuPDF -> Pillow -> OpenCV -> Tesseract."""
    import cv2
    import numpy as np
    import pymupdf
    import pytesseract
    import reportlab
    from PIL import Image
    from reportlab.pdfgen import canvas

    # 1. Generar PDF en memoria con ReportLab
    buffer_pdf = io.BytesIO()
    lienzo = canvas.Canvas(buffer_pdf)
    lienzo.setFont("Helvetica-Bold", 24)
    lienzo.drawString(72, 700, "DocuSmart Prueba OCR 2026")
    lienzo.save()
    bytes_pdf = buffer_pdf.getvalue()

    # 2. Leer texto y renderizar imagen con PyMuPDF
    documento = pymupdf.open(stream=bytes_pdf, filetype="pdf")
    try:
        pagina = documento[0]
        texto_pdf = pagina.get_text().strip()
        if "DocuSmart" not in texto_pdf:
            raise RuntimeError(f"PyMuPDF no extrajo el texto esperado. Leído: '{texto_pdf}'")
        pixmap = pagina.get_pixmap(dpi=200, alpha=False)
    finally:
        documento.close()

    # 3. Preprocesar imagen con Pillow y OpenCV
    imagen_pil = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
    imagen_gris = cv2.cvtColor(np.array(imagen_pil), cv2.COLOR_RGB2GRAY)
    _, imagen_binaria = cv2.threshold(
        imagen_gris, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU
    )

    # 4. Reconocer texto con Tesseract en español
    texto_ocr = pytesseract.image_to_string(
        Image.fromarray(imagen_binaria), lang="spa"
    ).strip()
    ocr_correcto = "docusmart" in texto_ocr.lower()
    detalle_versiones = f"PyMuPDF {pymupdf.__version__} | ReportLab {reportlab.__version__}"
    return detalle_versiones, ocr_correcto, texto_ocr


def verificar_pandas_y_excel() -> str:
    """Comprueba creación de DataFrame con Pandas y exportación a .xlsx con OpenPyXL."""
    import openpyxl
    import pandas as pd

    tabla = pd.DataFrame(
        [{"Documento": "Factura 001", "Importe": 1500.50, "Estado": "Procesado"}]
    )
    buffer_excel = io.BytesIO()
    tabla.to_excel(buffer_excel, index=False, engine="openpyxl")
    tamano = len(buffer_excel.getvalue())
    if tamano == 0:
        raise RuntimeError("La exportación a Excel en memoria generó 0 bytes.")
    return f"Pandas {pd.__version__} | OpenPyXL {openpyxl.__version__} ({tamano} bytes .xlsx)"


def ejecutar_verificacion() -> int:
    """Ejecuta todas las comprobaciones e imprime un resumen en consola."""
    print("=== Verificación del entorno DocuSmart ===\n")
    hubo_errores = False

    comprobaciones = [
        ("Python", lambda: print(f"[OK] Python: {verificar_python()}")),
        ("SQLite", lambda: print(f"[OK] SQLite: {verificar_sqlite()}")),
        ("OpenCV / Pillow", lambda: print(f"[OK] {verificar_opencv_y_pillow()}")),
        ("PySide6", lambda: print(f"[OK] {verificar_pyside6()}")),
    ]

    for nombre, funcion in comprobaciones:
        try:
            funcion()
        except Exception as error:
            hubo_errores = True
            print(f"[ERROR] {nombre}: {error}")

    try:
        info_tesseract, idiomas = verificar_tesseract()
        print(f"[OK] Tesseract: {info_tesseract}")
        print(f"     Idiomas disponibles: {', '.join(sorted(idiomas))}")
    except Exception as error:
        hubo_errores = True
        print(f"[ERROR] Tesseract: {error}")

    try:
        versiones_pdf, ocr_ok, texto_ocr = verificar_flujo_pdf_y_ocr()
        print(f"[OK] {versiones_pdf}")
        if ocr_ok:
            print(f"[OK] Flujo PDF -> OpenCV -> OCR: '{texto_ocr}'")
        else:
            print(f"[AVISO] Flujo OCR ejecutado, pero texto inesperado: '{texto_ocr}'")
    except Exception as error:
        hubo_errores = True
        print(f"[ERROR] Flujo PDF y OCR: {error}")

    try:
        print(f"[OK] {verificar_pandas_y_excel()}")
    except Exception as error:
        hubo_errores = True
        print(f"[ERROR] Pandas / Excel: {error}")

    print("\n=== Resultado final ===")
    if hubo_errores:
        print("Se detectaron errores. Revisá los mensajes [ERROR] antes de avanzar.")
        return 1

    print("Entorno verificado correctamente. Listo para la ETAPA 3.")
    return 0


if __name__ == "__main__":
    sys.exit(ejecutar_verificacion())