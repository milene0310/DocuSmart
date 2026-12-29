"""Repositorios CRUD para gestión documental, texto OCR, JSON, Excel y PDF."""

import hashlib
import json
import re
import sqlite3
from pathlib import Path
from typing import Any

from datos.conexion import inicializar_base_datos, resolver_ruta_bd, sesion_bd

TIPOS_ORIGEN_VALIDOS = ("pdf_digital", "pdf_escaneado", "imagen", "texto", "otro")
ESTADOS_OCR_VALIDOS = ("pendiente", "procesado", "revisado", "error")
ESTADOS_EXPORTACION_VALIDOS = ("pendiente", "exportado", "parcial", "error")
FORMATOS_EXPORTACION_VALIDOS = ("xlsx", "pdf", "csv", "json", "txt")
ESTADOS_REGISTRO_EXP_VALIDOS = ("ok", "error")
TIPOS_RESPALDO_VALIDOS = ("completo", "solo_bd", "automatico")
ESTADOS_HISTORIAL_VALIDOS = ("ok", "aviso", "error")

_SIN_CAMBIO = object()


def calcular_hash_sha256(ruta_archivo: Path | str) -> str:
    """Calcula el hash SHA-256 de un archivo local leyéndolo en bloques."""
    digest = hashlib.sha256()
    with Path(ruta_archivo).open("rb") as archivo:
        while bloque := archivo.read(65536):
            digest.update(bloque)
    return digest.hexdigest()


def _validar_opcion(valor: str, permitidos: tuple[str, ...], campo: str) -> str:
    if valor not in permitidos:
        raise ValueError(
            f"Valor inválido para '{campo}': {valor!r}. Permitidos: {permitidos}"
        )
    return valor


def _serializar_dict_json(datos: dict[str, Any] | None) -> str:
    if datos is None:
        return "{}"
    if not isinstance(datos, dict):
        raise TypeError("Se esperaba un diccionario para el campo JSON.")
    return json.dumps(datos, ensure_ascii=False)


def _serializar_lista_json(datos: list[Any] | None) -> str:
    if datos is None:
        return "[]"
    if not isinstance(datos, list):
        raise TypeError("Se esperaba una lista para el campo JSON.")
    return json.dumps(datos, ensure_ascii=False)


def _deserializar_dict_json(texto: str) -> dict[str, Any]:
    if not texto:
        return {}
    try:
        resultado = json.loads(texto)
        return resultado if isinstance(resultado, dict) else {}
    except (TypeError, json.JSONDecodeError):
        return {}


def _deserializar_lista_json(texto: str) -> list[Any]:
    if not texto:
        return []
    try:
        resultado = json.loads(texto)
        return resultado if isinstance(resultado, list) else []
    except (TypeError, json.JSONDecodeError):
        return []


def _construir_consulta_fts(texto: str) -> str:
    """Convierte una consulta libre en una expresión segura para SQLite FTS5."""
    tokens = re.findall(r"\w+", texto, flags=re.UNICODE)
    return " ".join(f'"{token}"*' for token in tokens if token)


def _fila_a_documento(
    fila: sqlite3.Row,
    etiquetas: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    datos = dict(fila)
    datos["datos_extraidos"] = _deserializar_dict_json(
        datos.pop("datos_extraidos_json", "{}")
    )
    datos["tablas_extraidas"] = _deserializar_lista_json(
        datos.pop("tablas_extraidas_json", "[]")
    )
    datos["etiquetas"] = etiquetas if etiquetas is not None else []
    return datos


class RepositorioCategorias:
    """Operaciones CRUD sobre categorías de documentos."""

    def __init__(self, ruta_bd: Path) -> None:
        self._ruta_bd = ruta_bd

    def crear(
        self,
        nombre: str,
        descripcion: str = "",
        color_hex: str = "#2E6F4E",
    ) -> int:
        nombre_limpio = nombre.strip()
        if not nombre_limpio:
            raise ValueError("El nombre de la categoría no puede estar vacío.")
        with sesion_bd(self._ruta_bd) as con:
            cursor = con.execute(
                """
                INSERT INTO categorias (nombre, descripcion, color_hex)
                VALUES (?, ?, ?)
                """,
                (nombre_limpio, descripcion.strip(), color_hex.strip() or "#2E6F4E"),
            )
            return int(cursor.lastrowid)

    def obtener_por_id(self, categoria_id: int) -> dict[str, Any] | None:
        with sesion_bd(self._ruta_bd) as con:
            fila = con.execute(
                "SELECT id, nombre, descripcion, color_hex, creado_en "
                "FROM categorias WHERE id = ?",
                (categoria_id,),
            ).fetchone()
            return dict(fila) if fila else None

    def obtener_por_nombre(self, nombre: str) -> dict[str, Any] | None:
        with sesion_bd(self._ruta_bd) as con:
            fila = con.execute(
                "SELECT id, nombre, descripcion, color_hex, creado_en "
                "FROM categorias WHERE nombre = ?",
                (nombre.strip(),),
            ).fetchone()
            return dict(fila) if fila else None

    def listar(self) -> list[dict[str, Any]]:
        with sesion_bd(self._ruta_bd) as con:
            filas = con.execute(
                """
                SELECT
                    c.id,
                    c.nombre,
                    c.descripcion,
                    c.color_hex,
                    c.creado_en,
                    COUNT(d.id) AS cantidad
                FROM categorias c
                LEFT JOIN documentos d ON d.categoria_id = c.id
                GROUP BY c.id
                ORDER BY c.nombre COLLATE NOCASE ASC
                """
            ).fetchall()
            return [dict(fila) for fila in filas]

    def actualizar(
        self,
        categoria_id: int,
        nombre: str,
        descripcion: str = "",
        color_hex: str = "#2E6F4E",
    ) -> bool:
        nombre_limpio = nombre.strip()
        if not nombre_limpio:
            raise ValueError("El nombre de la categoría no puede estar vacío.")
        with sesion_bd(self._ruta_bd) as con:
            cursor = con.execute(
                """
                UPDATE categorias
                SET nombre = ?, descripcion = ?, color_hex = ?
                WHERE id = ?
                """,
                (
                    nombre_limpio,
                    descripcion.strip(),
                    color_hex.strip() or "#2E6F4E",
                    categoria_id,
                ),
            )
            return cursor.rowcount > 0

    def eliminar(self, categoria_id: int) -> bool:
        with sesion_bd(self._ruta_bd) as con:
            cursor = con.execute(
                "DELETE FROM categorias WHERE id = ?",
                (categoria_id,),
            )
            return cursor.rowcount > 0


class RepositorioEtiquetas:
    """Operaciones CRUD sobre etiquetas transversales de documentos."""

    def __init__(self, ruta_bd: Path) -> None:
        self._ruta_bd = ruta_bd

    def crear(self, nombre: str, color_hex: str = "#475569") -> int:
        nombre_limpio = nombre.strip()
        if not nombre_limpio:
            raise ValueError("El nombre de la etiqueta no puede estar vacío.")
        with sesion_bd(self._ruta_bd) as con:
            cursor = con.execute(
                "INSERT INTO etiquetas (nombre, color_hex) VALUES (?, ?)",
                (nombre_limpio, color_hex.strip() or "#475569"),
            )
            return int(cursor.lastrowid)

    def obtener_por_nombre(self, nombre: str) -> dict[str, Any] | None:
        with sesion_bd(self._ruta_bd) as con:
            fila = con.execute(
                "SELECT id, nombre, color_hex FROM etiquetas WHERE nombre = ?",
                (nombre.strip(),),
            ).fetchone()
            return dict(fila) if fila else None

    def listar(self) -> list[dict[str, Any]]:
        with sesion_bd(self._ruta_bd) as con:
            filas = con.execute(
                """
                SELECT
                    e.id,
                    e.nombre,
                    e.color_hex,
                    COUNT(de.documento_id) AS cantidad
                FROM etiquetas e
                LEFT JOIN documento_etiquetas de ON de.etiqueta_id = e.id
                GROUP BY e.id
                ORDER BY e.nombre COLLATE NOCASE ASC
                """
            ).fetchall()
            return [dict(fila) for fila in filas]

    def eliminar(self, etiqueta_id: int) -> bool:
        with sesion_bd(self._ruta_bd) as con:
            cursor = con.execute(
                "DELETE FROM etiquetas WHERE id = ?",
                (etiqueta_id,),
            )
            return cursor.rowcount > 0


class RepositorioDocumentos:
    """CRUD documental con texto plano OCR, JSON flexible y tablas extraídas."""

    def __init__(self, ruta_bd: Path, fts5_activo: bool = True) -> None:
        self._ruta_bd = ruta_bd
        self._fts5_activo = fts5_activo

    def _cargar_etiquetas_por_documentos(
        self,
        con: sqlite3.Connection,
        documento_ids: list[int],
    ) -> dict[int, list[dict[str, Any]]]:
        mapa: dict[int, list[dict[str, Any]]] = {doc_id: [] for doc_id in documento_ids}
        if not documento_ids:
            return mapa

        marcadores = ",".join("?" for _ in documento_ids)
        filas = con.execute(
            f"""
            SELECT de.documento_id, e.id, e.nombre, e.color_hex
            FROM documento_etiquetas de
            JOIN etiquetas e ON e.id = de.etiqueta_id
            WHERE de.documento_id IN ({marcadores})
            ORDER BY e.nombre COLLATE NOCASE ASC
            """,
            documento_ids,
        ).fetchall()

        for fila in filas:
            mapa[int(fila["documento_id"])].append(
                {
                    "id": int(fila["id"]),
                    "nombre": str(fila["nombre"]),
                    "color_hex": str(fila["color_hex"]),
                }
            )
        return mapa

    def crear(
        self,
        *,
        titulo: str,
        nombre_archivo: str,
        ruta_archivo: str,
        extension: str = "",
        tamano_bytes: int = 0,
        hash_sha256: str = "",
        paginas_total: int = 1,
        tipo_origen: str = "otro",
        categoria_id: int | None = None,
        etiquetas_ids: list[int] | None = None,
        estado_ocr: str = "pendiente",
        idioma_ocr: str = "spa",
        texto_ocr: str = "",
        error_ocr: str = "",
        datos_extraidos: dict[str, Any] | None = None,
        tablas_extraidas: list[dict[str, Any]] | None = None,
        estado_exportacion: str = "pendiente",
        notas: str = "",
    ) -> int:
        titulo_limpio = titulo.strip() or nombre_archivo.strip()
        if not titulo_limpio:
            raise ValueError("El documento requiere un título o nombre de archivo.")

        tipo_validado = _validar_opcion(tipo_origen, TIPOS_ORIGEN_VALIDOS, "tipo_origen")
        ocr_validado = _validar_opcion(estado_ocr, ESTADOS_OCR_VALIDOS, "estado_ocr")
        exp_validado = _validar_opcion(
            estado_exportacion,
            ESTADOS_EXPORTACION_VALIDOS,
            "estado_exportacion",
        )
        datos_json = _serializar_dict_json(datos_extraidos)
        tablas_json = _serializar_lista_json(tablas_extraidas)

        with sesion_bd(self._ruta_bd) as con:
            cursor = con.execute(
                """
                INSERT INTO documentos (
                    titulo, nombre_archivo, ruta_archivo, extension,
                    tamano_bytes, hash_sha256, paginas_total, tipo_origen,
                    categoria_id, estado_ocr, idioma_ocr, texto_ocr,
                    error_ocr, datos_extraidos_json, tablas_extraidas_json,
                    estado_exportacion, notas
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    titulo_limpio,
                    nombre_archivo.strip(),
                    ruta_archivo.strip(),
                    extension.lower().strip(),
                    max(0, int(tamano_bytes)),
                    hash_sha256.strip(),
                    max(1, int(paginas_total)),
                    tipo_validado,
                    categoria_id,
                    ocr_validado,
                    idioma_ocr.strip() or "spa",
                    texto_ocr,
                    error_ocr,
                    datos_json,
                    tablas_json,
                    exp_validado,
                    notas,
                ),
            )
            documento_id = int(cursor.lastrowid)

            if etiquetas_ids:
                pares = [(documento_id, int(eid)) for eid in sorted(set(etiquetas_ids))]
                con.executemany(
                    """
                    INSERT OR IGNORE INTO documento_etiquetas (documento_id, etiqueta_id)
                    VALUES (?, ?)
                    """,
                    pares,
                )
            return documento_id

    def obtener_por_id(self, documento_id: int) -> dict[str, Any] | None:
        with sesion_bd(self._ruta_bd) as con:
            fila = con.execute(
                """
                SELECT d.*, c.nombre AS categoria_nombre
                FROM documentos d
                LEFT JOIN categorias c ON c.id = d.categoria_id
                WHERE d.id = ?
                """,
                (documento_id,),
            ).fetchone()
            if not fila:
                return None
            etiquetas = self._cargar_etiquetas_por_documentos(con, [documento_id])
            return _fila_a_documento(fila, etiquetas.get(documento_id, []))

    def buscar_por_hash(self, hash_sha256: str) -> dict[str, Any] | None:
        """Busca un documento existente por SHA-256 para evitar duplicados."""
        hash_limpio = hash_sha256.strip()
        if not hash_limpio:
            return None
        with sesion_bd(self._ruta_bd) as con:
            fila = con.execute(
                """
                SELECT d.*, c.nombre AS categoria_nombre
                FROM documentos d
                LEFT JOIN categorias c ON c.id = d.categoria_id
                WHERE d.hash_sha256 = ?
                ORDER BY d.id ASC
                LIMIT 1
                """,
                (hash_limpio,),
            ).fetchone()
            if not fila:
                return None
            doc_id = int(fila["id"])
            etiquetas = self._cargar_etiquetas_por_documentos(con, [doc_id])
            return _fila_a_documento(fila, etiquetas.get(doc_id, []))

    def _ejecutar_consulta_listar(
        self,
        con: sqlite3.Connection,
        *,
        filtro_rapido: str | None,
        categoria_id: int | None,
        etiqueta_id: int | None,
        estado_ocr: str | None,
        estado_exportacion: str | None,
        texto_busqueda: str,
        usar_fts: bool,
        limite: int,
        offset: int,
    ) -> list[sqlite3.Row]:
        uniones = ["LEFT JOIN categorias c ON c.id = d.categoria_id"]
        condiciones: list[str] = []
        parametros: list[Any] = []

        if filtro_rapido == "recientes":
            condiciones.append(
                "d.actualizado_en >= datetime('now', 'localtime', '-7 days')"
            )
        elif filtro_rapido == "sin_ocr":
            condiciones.append("d.estado_ocr = 'pendiente'")
        elif filtro_rapido == "incidencias":
            condiciones.append(
                "(d.estado_ocr = 'error' OR d.estado_exportacion = 'error')"
            )
        elif filtro_rapido == "sin_exportar":
            condiciones.append("d.estado_exportacion = 'pendiente'")

        if categoria_id is not None:
            condiciones.append("d.categoria_id = ?")
            parametros.append(categoria_id)

        if etiqueta_id is not None:
            uniones.append(
                "JOIN documento_etiquetas de_filtro ON de_filtro.documento_id = d.id"
            )
            condiciones.append("de_filtro.etiqueta_id = ?")
            parametros.append(etiqueta_id)

        if estado_ocr is not None:
            _validar_opcion(estado_ocr, ESTADOS_OCR_VALIDOS, "estado_ocr")
            condiciones.append("d.estado_ocr = ?")
            parametros.append(estado_ocr)

        if estado_exportacion is not None:
            _validar_opcion(
                estado_exportacion,
                ESTADOS_EXPORTACION_VALIDOS,
                "estado_exportacion",
            )
            condiciones.append("d.estado_exportacion = ?")
            parametros.append(estado_exportacion)

        busqueda_limpia = texto_busqueda.strip()
        if busqueda_limpia:
            consulta_fts = _construir_consulta_fts(busqueda_limpia) if usar_fts else ""
            if consulta_fts:
                uniones.append("JOIN documentos_fts fts ON fts.rowid = d.id")
                condiciones.append("documentos_fts MATCH ?")
                parametros.append(consulta_fts)
            else:
                patron = f"%{busqueda_limpia}%"
                condiciones.append(
                    "("
                    "d.titulo LIKE ? OR d.nombre_archivo LIKE ? OR "
                    "d.texto_ocr LIKE ? OR d.datos_extraidos_json LIKE ? OR "
                    "d.notas LIKE ?"
                    ")"
                )
                parametros.extend([patron, patron, patron, patron, patron])

        clausula_where = f"WHERE {' AND '.join(condiciones)}" if condiciones else ""
        clausula_join = "\n".join(uniones)
        sql = f"""
            SELECT d.*, c.nombre AS categoria_nombre
            FROM documentos d
            {clausula_join}
            {clausula_where}
            ORDER BY d.actualizado_en DESC, d.id DESC
            LIMIT ? OFFSET ?
        """
        parametros.extend([max(1, int(limite)), max(0, int(offset))])
        return con.execute(sql, parametros).fetchall()

    def listar(
        self,
        *,
        filtro_rapido: str | None = None,
        categoria_id: int | None = None,
        etiqueta_id: int | None = None,
        estado_ocr: str | None = None,
        estado_exportacion: str | None = None,
        texto_busqueda: str = "",
        limite: int = 200,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        """Lista documentos aplicando filtros rápidos, categoría, etiqueta y búsqueda."""
        with sesion_bd(self._ruta_bd) as con:
            try:
                filas = self._ejecutar_consulta_listar(
                    con,
                    filtro_rapido=filtro_rapido,
                    categoria_id=categoria_id,
                    etiqueta_id=etiqueta_id,
                    estado_ocr=estado_ocr,
                    estado_exportacion=estado_exportacion,
                    texto_busqueda=texto_busqueda,
                    usar_fts=self._fts5_activo,
                    limite=limite,
                    offset=offset,
                )
            except sqlite3.OperationalError:
                filas = self._ejecutar_consulta_listar(
                    con,
                    filtro_rapido=filtro_rapido,
                    categoria_id=categoria_id,
                    etiqueta_id=etiqueta_id,
                    estado_ocr=estado_ocr,
                    estado_exportacion=estado_exportacion,
                    texto_busqueda=texto_busqueda,
                    usar_fts=False,
                    limite=limite,
                    offset=offset,
                )

            doc_ids = [int(fila["id"]) for fila in filas]
            etiquetas_map = self._cargar_etiquetas_por_documentos(con, doc_ids)
            return [
                _fila_a_documento(fila, etiquetas_map.get(int(fila["id"]), []))
                for fila in filas
            ]

    def actualizar_metadatos(
        self,
        documento_id: int,
        *,
        titulo: Any = _SIN_CAMBIO,
        categoria_id: Any = _SIN_CAMBIO,
        estado_ocr: Any = _SIN_CAMBIO,
        estado_exportacion: Any = _SIN_CAMBIO,
        notas: Any = _SIN_CAMBIO,
        etiquetas_ids: Any = _SIN_CAMBIO,
    ) -> bool:
        """Actualiza solo los campos indicados de un documento existente."""
        asignaciones: list[str] = []
        parametros: list[Any] = []

        if titulo is not _SIN_CAMBIO:
            titulo_limpio = str(titulo).strip()
            if not titulo_limpio:
                raise ValueError("El título no puede estar vacío.")
            asignaciones.append("titulo = ?")
            parametros.append(titulo_limpio)

        if categoria_id is not _SIN_CAMBIO:
            asignaciones.append("categoria_id = ?")
            parametros.append(categoria_id)

        if estado_ocr is not _SIN_CAMBIO:
            asignaciones.append("estado_ocr = ?")
            parametros.append(
                _validar_opcion(str(estado_ocr), ESTADOS_OCR_VALIDOS, "estado_ocr")
            )

        if estado_exportacion is not _SIN_CAMBIO:
            asignaciones.append("estado_exportacion = ?")
            parametros.append(
                _validar_opcion(
                    str(estado_exportacion),
                    ESTADOS_EXPORTACION_VALIDOS,
                    "estado_exportacion",
                )
            )

        if notas is not _SIN_CAMBIO:
            asignaciones.append("notas = ?")
            parametros.append(str(notas))

        if not asignaciones and etiquetas_ids is _SIN_CAMBIO:
            return False

        with sesion_bd(self._ruta_bd) as con:
            existe = con.execute(
                "SELECT 1 FROM documentos WHERE id = ?",
                (documento_id,),
            ).fetchone()
            if not existe:
                return False

            asignaciones.append("actualizado_en = datetime('now', 'localtime')")
            parametros.append(documento_id)
            con.execute(
                f"UPDATE documentos SET {', '.join(asignaciones)} WHERE id = ?",
                parametros,
            )

            if etiquetas_ids is not _SIN_CAMBIO:
                con.execute(
                    "DELETE FROM documento_etiquetas WHERE documento_id = ?",
                    (documento_id,),
                )
                if etiquetas_ids:
                    pares = [
                        (documento_id, int(eid)) for eid in sorted(set(etiquetas_ids))
                    ]
                    con.executemany(
                        """
                        INSERT OR IGNORE INTO documento_etiquetas
                        (documento_id, etiqueta_id)
                        VALUES (?, ?)
                        """,
                        pares,
                    )
            return True

    def guardar_resultado_ocr(
        self,
        documento_id: int,
        *,
        texto_ocr: str,
        estado_ocr: str = "procesado",
        error_ocr: str = "",
        idioma_ocr: str | None = None,
        tipo_origen: str | None = None,
        paginas_total: int | None = None,
        datos_extraidos: dict[str, Any] | None = None,
        fusionar_datos: bool = True,
        tablas_extraidas: list[dict[str, Any]] | None = None,
    ) -> bool:
        """Guarda texto plano OCR, metadatos flexibles JSON y tablas detectadas."""
        estado_validado = _validar_opcion(estado_ocr, ESTADOS_OCR_VALIDOS, "estado_ocr")
        with sesion_bd(self._ruta_bd) as con:
            fila = con.execute(
                "SELECT datos_extraidos_json FROM documentos WHERE id = ?",
                (documento_id,),
            ).fetchone()
            if not fila:
                return False

            asignaciones = [
                "texto_ocr = ?",
                "estado_ocr = ?",
                "error_ocr = ?",
                "actualizado_en = datetime('now', 'localtime')",
            ]
            parametros: list[Any] = [texto_ocr, estado_validado, error_ocr]

            if idioma_ocr is not None:
                asignaciones.append("idioma_ocr = ?")
                parametros.append(idioma_ocr.strip() or "spa")

            if tipo_origen is not None:
                asignaciones.append("tipo_origen = ?")
                parametros.append(
                    _validar_opcion(tipo_origen, TIPOS_ORIGEN_VALIDOS, "tipo_origen")
                )

            if paginas_total is not None:
                asignaciones.append("paginas_total = ?")
                parametros.append(max(1, int(paginas_total)))

            if datos_extraidos is not None:
                if fusionar_datos:
                    actuales = _deserializar_dict_json(fila["datos_extraidos_json"])
                    actuales.update(datos_extraidos)
                    datos_json = _serializar_dict_json(actuales)
                else:
                    datos_json = _serializar_dict_json(datos_extraidos)
                asignaciones.append("datos_extraidos_json = ?")
                parametros.append(datos_json)

            if tablas_extraidas is not None:
                asignaciones.append("tablas_extraidas_json = ?")
                parametros.append(_serializar_lista_json(tablas_extraidas))

            parametros.append(documento_id)
            con.execute(
                f"UPDATE documentos SET {', '.join(asignaciones)} WHERE id = ?",
                parametros,
            )
            return True

    def fusionar_datos_extraidos(
        self,
        documento_id: int,
        nuevos_campos: dict[str, Any],
    ) -> bool:
        """Agrega o actualiza claves puntuales dentro de datos_extraidos_json."""
        if not isinstance(nuevos_campos, dict):
            raise TypeError("Se esperaba un diccionario de campos.")
        with sesion_bd(self._ruta_bd) as con:
            fila = con.execute(
                "SELECT datos_extraidos_json FROM documentos WHERE id = ?",
                (documento_id,),
            ).fetchone()
            if not fila:
                return False
            actuales = _deserializar_dict_json(fila["datos_extraidos_json"])
            actuales.update(nuevos_campos)
            con.execute(
                """
                UPDATE documentos
                SET datos_extraidos_json = ?,
                    actualizado_en = datetime('now', 'localtime')
                WHERE id = ?
                """,
                (_serializar_dict_json(actuales), documento_id),
            )
            return True

    def guardar_tablas_extraidas(
        self,
        documento_id: int,
        tablas: list[dict[str, Any]],
    ) -> bool:
        """Reemplaza la lista de tablas extraídas listas para exportar a Excel/PDF."""
        tablas_json = _serializar_lista_json(tablas)
        with sesion_bd(self._ruta_bd) as con:
            cursor = con.execute(
                """
                UPDATE documentos
                SET tablas_extraidas_json = ?,
                    actualizado_en = datetime('now', 'localtime')
                WHERE id = ?
                """,
                (tablas_json, documento_id),
            )
            return cursor.rowcount > 0

    def eliminar(self, documento_id: int) -> bool:
        with sesion_bd(self._ruta_bd) as con:
            cursor = con.execute(
                "DELETE FROM documentos WHERE id = ?",
                (documento_id,),
            )
            return cursor.rowcount > 0


class RepositorioExportaciones:
    """Registro y trazabilidad de exportaciones a Excel, PDF, CSV, JSON y TXT."""

    def __init__(self, ruta_bd: Path) -> None:
        self._ruta_bd = ruta_bd

    def registrar(
        self,
        *,
        tipo_formato: str,
        nombre_archivo: str,
        ruta_archivo: str,
        documento_ids: list[int] | None = None,
        filtros: dict[str, Any] | None = None,
        estado: str = "ok",
        mensaje_error: str = "",
        marcar_documentos: bool = True,
    ) -> int:
        formato = _validar_opcion(
            tipo_formato.lower(),
            FORMATOS_EXPORTACION_VALIDOS,
            "tipo_formato",
        )
        estado_val = _validar_opcion(
            estado,
            ESTADOS_REGISTRO_EXP_VALIDOS,
            "estado",
        )
        ids_unicos = sorted(set(int(did) for did in (documento_ids or [])))
        filtros_json = _serializar_dict_json(filtros)

        with sesion_bd(self._ruta_bd) as con:
            cursor = con.execute(
                """
                INSERT INTO exportaciones (
                    tipo_formato, nombre_archivo, ruta_archivo,
                    cantidad_documentos, filtros_json, estado, mensaje_error
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    formato,
                    nombre_archivo.strip(),
                    ruta_archivo.strip(),
                    len(ids_unicos),
                    filtros_json,
                    estado_val,
                    mensaje_error,
                ),
            )
            exportacion_id = int(cursor.lastrowid)

            if ids_unicos:
                con.executemany(
                    """
                    INSERT OR IGNORE INTO exportacion_documentos
                    (exportacion_id, documento_id)
                    VALUES (?, ?)
                    """,
                    [(exportacion_id, doc_id) for doc_id in ids_unicos],
                )
                if estado_val == "ok" and marcar_documentos:
                    marcadores = ",".join("?" for _ in ids_unicos)
                    con.execute(
                        f"""
                        UPDATE documentos
                        SET estado_exportacion = 'exportado',
                            actualizado_en = datetime('now', 'localtime')
                        WHERE id IN ({marcadores})
                        """,
                        ids_unicos,
                    )
            return exportacion_id

    def listar(self, limite: int = 100) -> list[dict[str, Any]]:
        with sesion_bd(self._ruta_bd) as con:
            filas = con.execute(
                """
                SELECT * FROM exportaciones
                ORDER BY creado_en DESC, id DESC
                LIMIT ?
                """,
                (max(1, int(limite)),),
            ).fetchall()
            resultado: list[dict[str, Any]] = []
            for fila in filas:
                item = dict(fila)
                item["filtros"] = _deserializar_dict_json(item.pop("filtros_json", "{}"))
                resultado.append(item)
            return resultado

    def obtener_documentos_ids(self, exportacion_id: int) -> list[int]:
        with sesion_bd(self._ruta_bd) as con:
            filas = con.execute(
                """
                SELECT documento_id FROM exportacion_documentos
                WHERE exportacion_id = ?
                ORDER BY documento_id ASC
                """,
                (exportacion_id,),
            ).fetchall()
            return [int(fila["documento_id"]) for fila in filas]


class RepositorioRespaldos:
    """Registro de copias de seguridad locales."""

    def __init__(self, ruta_bd: Path) -> None:
        self._ruta_bd = ruta_bd

    def registrar(
        self,
        *,
        nombre_archivo: str,
        ruta_archivo: str,
        tamano_bytes: int,
        tipo: str = "completo",
        cantidad_documentos: int = 0,
    ) -> int:
        tipo_val = _validar_opcion(tipo, TIPOS_RESPALDO_VALIDOS, "tipo")
        with sesion_bd(self._ruta_bd) as con:
            cursor = con.execute(
                """
                INSERT INTO respaldos (
                    nombre_archivo, ruta_archivo, tamano_bytes,
                    tipo, cantidad_documentos
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (
                    nombre_archivo.strip(),
                    ruta_archivo.strip(),
                    max(0, int(tamano_bytes)),
                    tipo_val,
                    max(0, int(cantidad_documentos)),
                ),
            )
            return int(cursor.lastrowid)

    def obtener_ultimo(self) -> dict[str, Any] | None:
        with sesion_bd(self._ruta_bd) as con:
            fila = con.execute(
                """
                SELECT * FROM respaldos
                ORDER BY creado_en DESC, id DESC
                LIMIT 1
                """
            ).fetchone()
            return dict(fila) if fila else None

    def listar(self, limite: int = 50) -> list[dict[str, Any]]:
        with sesion_bd(self._ruta_bd) as con:
            filas = con.execute(
                """
                SELECT * FROM respaldos
                ORDER BY creado_en DESC, id DESC
                LIMIT ?
                """,
                (max(1, int(limite)),),
            ).fetchall()
            return [dict(fila) for fila in filas]


class RepositorioHistorial:
    """Registro persistente de procesos OCR, automatizaciones y errores."""

    def __init__(self, ruta_bd: Path) -> None:
        self._ruta_bd = ruta_bd

    def registrar(
        self,
        *,
        tipo_proceso: str,
        estado: str = "ok",
        detalle: str = "",
        documento_id: int | None = None,
        duracion_ms: int = 0,
    ) -> int:
        estado_val = _validar_opcion(estado, ESTADOS_HISTORIAL_VALIDOS, "estado")
        with sesion_bd(self._ruta_bd) as con:
            cursor = con.execute(
                """
                INSERT INTO historial_procesos (
                    documento_id, tipo_proceso, estado, detalle, duracion_ms
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (
                    documento_id,
                    tipo_proceso.strip(),
                    estado_val,
                    detalle,
                    max(0, int(duracion_ms)),
                ),
            )
            return int(cursor.lastrowid)

    def listar(
        self,
        *,
        limite: int = 100,
        documento_id: int | None = None,
        solo_errores: bool = False,
    ) -> list[dict[str, Any]]:
        condiciones: list[str] = []
        parametros: list[Any] = []
        if documento_id is not None:
            condiciones.append("documento_id = ?")
            parametros.append(documento_id)
        if solo_errores:
            condiciones.append("estado = 'error'")

        where = f"WHERE {' AND '.join(condiciones)}" if condiciones else ""
        parametros.append(max(1, int(limite)))
        with sesion_bd(self._ruta_bd) as con:
            filas = con.execute(
                f"""
                SELECT * FROM historial_procesos
                {where}
                ORDER BY creado_en DESC, id DESC
                LIMIT ?
                """,
                parametros,
            ).fetchall()
            return [dict(fila) for fila in filas]


class AlmacenDatos:
    """Fachada principal que inicializa SQLite y expone todos los repositorios."""

    def __init__(self, ruta_bd: Path | str | None = None) -> None:
        self.ruta_bd = resolver_ruta_bd(ruta_bd)
        info = inicializar_base_datos(self.ruta_bd)
        self.version_esquema: int = int(info["version_esquema"])
        self.fts5_activo: bool = bool(info["fts5_activo"])

        self.categorias = RepositorioCategorias(self.ruta_bd)
        self.etiquetas = RepositorioEtiquetas(self.ruta_bd)
        self.documentos = RepositorioDocumentos(
            self.ruta_bd,
            fts5_activo=self.fts5_activo,
        )
        self.exportaciones = RepositorioExportaciones(self.ruta_bd)
        self.respaldos = RepositorioRespaldos(self.ruta_bd)
        self.historial = RepositorioHistorial(self.ruta_bd)

    def obtener_resumen_inicio(self) -> dict[str, Any]:
        """Devuelve conteos en tiempo real para Inicio, Explorador y Configuración."""
        with sesion_bd(self.ruta_bd) as con:
            fila = con.execute(
                """
                SELECT
                    COUNT(*) AS total_documentos,
                    COALESCE(SUM(CASE WHEN estado_ocr IN ('procesado', 'revisado') THEN 1 ELSE 0 END), 0) AS procesados_ocr,
                    COALESCE(SUM(CASE WHEN estado_ocr = 'pendiente' THEN 1 ELSE 0 END), 0) AS sin_ocr,
                    COALESCE(SUM(CASE WHEN estado_ocr = 'error' OR estado_exportacion = 'error' THEN 1 ELSE 0 END), 0) AS incidencias,
                    COALESCE(SUM(CASE WHEN estado_exportacion = 'pendiente' THEN 1 ELSE 0 END), 0) AS sin_exportar,
                    COALESCE(SUM(CASE WHEN actualizado_en >= datetime('now', 'localtime', '-7 days') THEN 1 ELSE 0 END), 0) AS recientes
                FROM documentos
                """
            ).fetchone()
            total_exportaciones = con.execute(
                "SELECT COUNT(*) FROM exportaciones WHERE estado = 'ok'"
            ).fetchone()[0]

        ultimo_respaldo = self.respaldos.obtener_ultimo()
        return {
            "total_documentos": int(fila["total_documentos"]),
            "procesados_ocr": int(fila["procesados_ocr"]),
            "sin_ocr": int(fila["sin_ocr"]),
            "incidencias": int(fila["incidencias"]),
            "sin_exportar": int(fila["sin_exportar"]),
            "recientes": int(fila["recientes"]),
            "total_exportaciones": int(total_exportaciones),
            "ultimo_respaldo": ultimo_respaldo["creado_en"] if ultimo_respaldo else None,
            "categorias": self.categorias.listar(),
            "etiquetas": self.etiquetas.listar(),
        }