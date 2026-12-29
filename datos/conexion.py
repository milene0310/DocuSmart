"""Conexión, esquema SQLite, índice FTS5 y datos semilla de DocuSmart."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

VERSION_ESQUEMA = 1

RUTA_BD_POR_DEFECTO = (
    Path(__file__).resolve().parent.parent
    / "datos_locales"
    / "base_datos"
    / "docusmart.db"
)

CATEGORIAS_BASE: tuple[tuple[str, str, str], ...] = (
    ("Facturas", "Facturas emitidas o recibidas", "#2E6F4E"),
    ("Contratos", "Contratos, acuerdos y adendas", "#3B6E8C"),
    ("Comprobantes", "Recibos, tickets y comprobantes varios", "#9A5B06"),
)

ETIQUETAS_BASE: tuple[tuple[str, str], ...] = (
    ("Urgente", "#B91C1C"),
    ("Revisado", "#1D5A3B"),
)

SQL_ESQUEMA = """
CREATE TABLE IF NOT EXISTS categorias (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL UNIQUE COLLATE NOCASE,
    descripcion TEXT NOT NULL DEFAULT '',
    color_hex TEXT NOT NULL DEFAULT '#2E6F4E',
    creado_en TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS etiquetas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL UNIQUE COLLATE NOCASE,
    color_hex TEXT NOT NULL DEFAULT '#475569'
);

CREATE TABLE IF NOT EXISTS documentos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    titulo TEXT NOT NULL,
    nombre_archivo TEXT NOT NULL,
    ruta_archivo TEXT NOT NULL,
    extension TEXT NOT NULL DEFAULT '',
    tamano_bytes INTEGER NOT NULL DEFAULT 0,
    hash_sha256 TEXT NOT NULL DEFAULT '',
    paginas_total INTEGER NOT NULL DEFAULT 1,
    tipo_origen TEXT NOT NULL DEFAULT 'otro'
        CHECK (tipo_origen IN ('pdf_digital', 'pdf_escaneado', 'imagen', 'texto', 'otro')),
    categoria_id INTEGER,
    estado_ocr TEXT NOT NULL DEFAULT 'pendiente'
        CHECK (estado_ocr IN ('pendiente', 'procesado', 'revisado', 'error')),
    idioma_ocr TEXT NOT NULL DEFAULT 'spa',
    texto_ocr TEXT NOT NULL DEFAULT '',
    error_ocr TEXT NOT NULL DEFAULT '',
    datos_extraidos_json TEXT NOT NULL DEFAULT '{}',
    tablas_extraidas_json TEXT NOT NULL DEFAULT '[]',
    estado_exportacion TEXT NOT NULL DEFAULT 'pendiente'
        CHECK (estado_exportacion IN ('pendiente', 'exportado', 'parcial', 'error')),
    notas TEXT NOT NULL DEFAULT '',
    creado_en TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    actualizado_en TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (categoria_id) REFERENCES categorias(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_documentos_categoria
    ON documentos(categoria_id);
CREATE INDEX IF NOT EXISTS idx_documentos_estado_ocr
    ON documentos(estado_ocr);
CREATE INDEX IF NOT EXISTS idx_documentos_estado_exportacion
    ON documentos(estado_exportacion);
CREATE INDEX IF NOT EXISTS idx_documentos_hash
    ON documentos(hash_sha256);
CREATE INDEX IF NOT EXISTS idx_documentos_actualizado
    ON documentos(actualizado_en DESC);

CREATE TABLE IF NOT EXISTS documento_etiquetas (
    documento_id INTEGER NOT NULL,
    etiqueta_id INTEGER NOT NULL,
    PRIMARY KEY (documento_id, etiqueta_id),
    FOREIGN KEY (documento_id) REFERENCES documentos(id) ON DELETE CASCADE,
    FOREIGN KEY (etiqueta_id) REFERENCES etiquetas(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS exportaciones (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tipo_formato TEXT NOT NULL
        CHECK (tipo_formato IN ('xlsx', 'pdf', 'csv', 'json', 'txt')),
    nombre_archivo TEXT NOT NULL,
    ruta_archivo TEXT NOT NULL,
    cantidad_documentos INTEGER NOT NULL DEFAULT 0,
    filtros_json TEXT NOT NULL DEFAULT '{}',
    estado TEXT NOT NULL DEFAULT 'ok'
        CHECK (estado IN ('ok', 'error')),
    mensaje_error TEXT NOT NULL DEFAULT '',
    creado_en TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS exportacion_documentos (
    exportacion_id INTEGER NOT NULL,
    documento_id INTEGER NOT NULL,
    PRIMARY KEY (exportacion_id, documento_id),
    FOREIGN KEY (exportacion_id) REFERENCES exportaciones(id) ON DELETE CASCADE,
    FOREIGN KEY (documento_id) REFERENCES documentos(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS respaldos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre_archivo TEXT NOT NULL,
    ruta_archivo TEXT NOT NULL,
    tamano_bytes INTEGER NOT NULL DEFAULT 0,
    tipo TEXT NOT NULL DEFAULT 'completo'
        CHECK (tipo IN ('completo', 'solo_bd', 'automatico')),
    cantidad_documentos INTEGER NOT NULL DEFAULT 0,
    creado_en TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS historial_procesos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    documento_id INTEGER,
    tipo_proceso TEXT NOT NULL,
    estado TEXT NOT NULL DEFAULT 'ok'
        CHECK (estado IN ('ok', 'aviso', 'error')),
    detalle TEXT NOT NULL DEFAULT '',
    duracion_ms INTEGER NOT NULL DEFAULT 0,
    creado_en TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (documento_id) REFERENCES documentos(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_historial_documento
    ON historial_procesos(documento_id);
CREATE INDEX IF NOT EXISTS idx_historial_creado
    ON historial_procesos(creado_en DESC);
"""

SQL_FTS5 = """
CREATE VIRTUAL TABLE IF NOT EXISTS documentos_fts USING fts5(
    titulo,
    nombre_archivo,
    texto_ocr,
    datos_extraidos_json,
    notas,
    content='documentos',
    content_rowid='id',
    tokenize='unicode61 remove_diacritics 2'
);

CREATE TRIGGER IF NOT EXISTS trg_documentos_fts_insert
AFTER INSERT ON documentos BEGIN
    INSERT INTO documentos_fts(
        rowid, titulo, nombre_archivo, texto_ocr, datos_extraidos_json, notas
    ) VALUES (
        new.id, new.titulo, new.nombre_archivo, new.texto_ocr,
        new.datos_extraidos_json, new.notas
    );
END;

CREATE TRIGGER IF NOT EXISTS trg_documentos_fts_delete
AFTER DELETE ON documentos BEGIN
    INSERT INTO documentos_fts(
        documentos_fts, rowid, titulo, nombre_archivo, texto_ocr,
        datos_extraidos_json, notas
    ) VALUES (
        'delete', old.id, old.titulo, old.nombre_archivo, old.texto_ocr,
        old.datos_extraidos_json, old.notas
    );
END;

CREATE TRIGGER IF NOT EXISTS trg_documentos_fts_update
AFTER UPDATE OF titulo, nombre_archivo, texto_ocr, datos_extraidos_json, notas
ON documentos BEGIN
    INSERT INTO documentos_fts(
        documentos_fts, rowid, titulo, nombre_archivo, texto_ocr,
        datos_extraidos_json, notas
    ) VALUES (
        'delete', old.id, old.titulo, old.nombre_archivo, old.texto_ocr,
        old.datos_extraidos_json, old.notas
    );
    INSERT INTO documentos_fts(
        rowid, titulo, nombre_archivo, texto_ocr, datos_extraidos_json, notas
    ) VALUES (
        new.id, new.titulo, new.nombre_archivo, new.texto_ocr,
        new.datos_extraidos_json, new.notas
    );
END;
"""


def resolver_ruta_bd(ruta_bd: Path | str | None = None) -> Path:
    """Devuelve la ruta efectiva de la base SQLite de DocuSmart."""
    return Path(ruta_bd) if ruta_bd is not None else RUTA_BD_POR_DEFECTO


def crear_conexion(ruta_bd: Path | str | None = None) -> sqlite3.Connection:
    """Abre una conexión SQLite configurada con claves foráneas y modo WAL."""
    ruta = resolver_ruta_bd(ruta_bd)
    ruta.parent.mkdir(parents=True, exist_ok=True)

    conexion = sqlite3.connect(str(ruta), timeout=10.0)
    conexion.row_factory = sqlite3.Row
    conexion.execute("PRAGMA foreign_keys = ON;")
    conexion.execute("PRAGMA busy_timeout = 5000;")
    conexion.execute("PRAGMA journal_mode = WAL;")
    return conexion


@contextmanager
def sesion_bd(ruta_bd: Path | str | None = None) -> Iterator[sqlite3.Connection]:
    """Provee una transacción segura con commit automático y rollback ante errores."""
    conexion = crear_conexion(ruta_bd)
    try:
        yield conexion
        conexion.commit()
    except Exception:
        conexion.rollback()
        raise
    finally:
        conexion.close()


def _configurar_fts5(conexion: sqlite3.Connection) -> bool:
    """Crea la tabla virtual FTS5 y sus triggers si SQLite la soporta."""
    try:
        conexion.executescript(SQL_FTS5)
        return True
    except sqlite3.OperationalError:
        return False


def inicializar_base_datos(ruta_bd: Path | str | None = None) -> dict[str, Any]:
    """Crea tablas, índices, FTS5 y registros semilla si aún no existen."""
    ruta = resolver_ruta_bd(ruta_bd)
    conexion = crear_conexion(ruta)
    try:
        conexion.executescript(SQL_ESQUEMA)
        fts5_activo = _configurar_fts5(conexion)

        conexion.executemany(
            """
            INSERT OR IGNORE INTO categorias (nombre, descripcion, color_hex)
            VALUES (?, ?, ?)
            """,
            CATEGORIAS_BASE,
        )
        conexion.executemany(
            """
            INSERT OR IGNORE INTO etiquetas (nombre, color_hex)
            VALUES (?, ?)
            """,
            ETIQUETAS_BASE,
        )
        conexion.execute(f"PRAGMA user_version = {VERSION_ESQUEMA};")
        conexion.commit()
        return {
            "ruta": str(ruta),
            "version_esquema": VERSION_ESQUEMA,
            "fts5_activo": fts5_activo,
        }
    finally:
        conexion.close()