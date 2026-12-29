"""Prueba integral de la Etapa 4 sobre una base SQLite temporal."""

import tempfile
from pathlib import Path

from datos.repositorios import AlmacenDatos, calcular_hash_sha256


def ejecutar_pruebas() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        ruta_tmp = Path(tmp)
        ruta_bd = ruta_tmp / "prueba.db"
        archivo_demo = ruta_tmp / "factura_demo.pdf"
        archivo_demo.write_bytes(b"%PDF-1.4 contenido de prueba")

        almacen = AlmacenDatos(ruta_bd)
        print(f"Esquema v{almacen.version_esquema} | FTS5 activo: {almacen.fts5_activo}")

        cat_fact = almacen.categorias.obtener_por_nombre("Facturas")
        et_urg = almacen.etiquetas.obtener_por_nombre("Urgente")
        et_rev = almacen.etiquetas.obtener_por_nombre("Revisado")
        assert cat_fact and et_urg and et_rev

        digest = calcular_hash_sha256(archivo_demo)
        doc_id = almacen.documentos.crear(
            titulo="Factura Estudio Sur 001-00045",
            nombre_archivo="factura_demo.pdf",
            ruta_archivo=str(archivo_demo),
            extension=".pdf",
            tamano_bytes=archivo_demo.stat().st_size,
            hash_sha256=digest,
            paginas_total=2,
            tipo_origen="pdf_digital",
            categoria_id=cat_fact["id"],
            etiquetas_ids=[et_urg["id"]],
        )
        assert almacen.documentos.buscar_por_hash(digest)["id"] == doc_id

        almacen.documentos.guardar_resultado_ocr(
            doc_id,
            texto_ocr="Facturación marzo. Proveedor Estudio Sur. Total $1.500,50.",
            estado_ocr="procesado",
            datos_extraidos={
                "emisor": "Estudio Sur",
                "numero_comprobante": "A-001-00045",
                "moneda": "UYU",
                "total": 1500.50,
            },
            tablas_extraidas=[
                {
                    "pagina": 1,
                    "nombre": "Conceptos",
                    "encabezados": ["Descripción", "Importe"],
                    "filas": [["Honorarios contables", 1500.50]],
                }
            ],
        )
        almacen.documentos.fusionar_datos_extraidos(
            doc_id,
            {"iva": 330.11, "cuenta_contable": "5101"},
        )
        almacen.documentos.actualizar_metadatos(
            doc_id,
            etiquetas_ids=[et_urg["id"], et_rev["id"]],
            estado_ocr="revisado",
        )

        # Búsqueda sin tildes, con guion y dentro del JSON flexible
        assert len(almacen.documentos.listar(texto_busqueda="facturacion")) == 1
        assert len(almacen.documentos.listar(texto_busqueda="001-00045")) == 1
        assert len(almacen.documentos.listar(texto_busqueda="5101")) == 1
        assert len(almacen.documentos.listar(texto_busqueda='"""---***')) == 0

        # Trazabilidad de exportación Excel (marca estado_exportacion = 'exportado')
        exp_id = almacen.exportaciones.registrar(
            tipo_formato="xlsx",
            nombre_archivo="facturas_marzo.xlsx",
            ruta_archivo="datos_locales/exportaciones/facturas_marzo.xlsx",
            documento_ids=[doc_id],
            filtros={"categoria": "Facturas"},
        )
        assert almacen.exportaciones.obtener_documentos_ids(exp_id) == [doc_id]
        assert almacen.documentos.obtener_por_id(doc_id)["estado_exportacion"] == "exportado"

        almacen.respaldos.registrar(
            nombre_archivo="respaldo_demo.zip",
            ruta_archivo="datos_locales/respaldos/respaldo_demo.zip",
            tamano_bytes=204800,
            cantidad_documentos=1,
        )
        almacen.historial.registrar(
            tipo_proceso="ocr",
            estado="ok",
            detalle="Procesado OK",
            documento_id=doc_id,
            duracion_ms=240,
        )

        assert almacen.obtener_resumen_inicio()["total_documentos"] == 1
        assert almacen.documentos.eliminar(doc_id)
        assert almacen.obtener_resumen_inicio()["total_documentos"] == 0
        assert almacen.exportaciones.obtener_documentos_ids(exp_id) == []
        print("OK: todas las pruebas de la Etapa 4 pasaron correctamente.")


if __name__ == "__main__":
    ejecutar_pruebas()