"""Ventana principal de DocuSmart: cinta de comandos (Ribbon), explorador y SQLite."""

import sqlite3
from typing import Any

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QSizePolicy,
    QSplitter,
    QStackedWidget,
    QStatusBar,
    QTableWidget,
    QTableWidgetItem,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from configuracion.ajustes import (
    RUTA_DATOS_LOCALES,
    TEMA_POR_DEFECTO,
    VERSION_APP,
    guardar_configuracion,
    obtener_ruta_tema,
)
from configuracion.idiomas import GestorIdiomas
from datos.repositorios import AlmacenDatos
from interfaz.componentes.iconos import crear_icono

GRUPOS_CINTA: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("gestion", ("inicio", "documentos", "busqueda")),
    ("ocr_flujos", ("ocr", "automatizacion")),
    ("salida", ("reportes", "conversor")),
    ("sistema", ("respaldos", "configuracion")),
)

COLORES_ICONOS: dict[str, dict[str, str]] = {
    "claro": {"inactivo": "#24402D", "activo": "#FFFFFF"},
    "oscuro": {"inactivo": "#CBD5E1", "activo": "#0F172A"},
}

FILTRO_POR_DEFECTO: tuple[str, Any] = ("rapido", "todos")


def aplicar_tema(aplicacion: QApplication, tema: str) -> bool:
    """Carga y aplica la hoja de estilos QSS correspondiente al tema ('claro' u 'oscuro')."""
    ruta_qss = obtener_ruta_tema(tema)
    if not ruta_qss.exists():
        print(f"[AVISO] No se encontró la hoja de estilos: {ruta_qss}")
        return False
    try:
        estilos = ruta_qss.read_text(encoding="utf-8")
        aplicacion.setStyleSheet(estilos)
        return True
    except OSError as error:
        print(f"[AVISO] No se pudo cargar el tema '{tema}': {error}")
        return False


class VentanaPrincipal(QMainWindow):
    """Shell de escritorio tipo Cinta (Ribbon) conectado a SQLite mediante AlmacenDatos."""

    def __init__(
        self,
        idiomas: GestorIdiomas,
        configuracion: dict[str, str],
        almacen: AlmacenDatos | None = None,
    ) -> None:
        super().__init__()
        self._idiomas = idiomas
        self._configuracion = configuracion
        self._tema_actual = configuracion.get("tema", TEMA_POR_DEFECTO)
        self._vista_actual = "inicio"
        self._botones_cinta: dict[str, QToolButton] = {}
        self._indices_vistas: dict[str, int] = {}

        self._almacen: AlmacenDatos | None = None
        self._error_bd = ""
        self._filtro_activo: tuple[str, Any] = FILTRO_POR_DEFECTO
        self._etiqueta_filtro_activo = ""
        self._consulta_activa = ""
        self._total_documentos = 0
        self._expansion_explorador: dict[str, bool] = {
            "biblioteca": True,
            "categorias": True,
            "etiquetas": False,
        }

        self._inicializar_almacen(almacen)

        self.setWindowTitle(self._tr("app.nombre"))
        self.setMinimumSize(1024, 650)
        self.resize(1260, 760)

        self._construir_interfaz()
        self._configurar_atajos()
        self._actualizar_controles_tema()
        self._cambiar_vista("inicio", mostrar_estado=False)
        self.refrescar_datos()

    def _inicializar_almacen(self, almacen: AlmacenDatos | None) -> None:
        if almacen is not None:
            self._almacen = almacen
            return
        try:
            self._almacen = AlmacenDatos()
        except (sqlite3.Error, OSError) as error:
            self._almacen = None
            self._error_bd = str(error)

    def _tr(self, clave: str, **parametros: object) -> str:
        return self._idiomas.traducir(clave, **parametros)

    def _construir_interfaz(self) -> None:
        contenedor = QWidget()
        contenedor.setObjectName("contenedorPrincipal")
        layout_raiz = QVBoxLayout(contenedor)
        layout_raiz.setContentsMargins(0, 0, 0, 0)
        layout_raiz.setSpacing(0)

        layout_raiz.addWidget(self._crear_barra_titulo())
        layout_raiz.addWidget(self._crear_cinta_comandos())

        divisor = QSplitter(Qt.Orientation.Horizontal)
        divisor.setObjectName("divisorPrincipal")
        divisor.setHandleWidth(1)
        divisor.setChildrenCollapsible(False)

        divisor.addWidget(self._crear_panel_explorador())
        divisor.addWidget(self._crear_panel_workspace())
        divisor.setStretchFactor(0, 0)
        divisor.setStretchFactor(1, 1)
        divisor.setSizes([230, 1030])

        layout_raiz.addWidget(divisor, stretch=1)
        self.setCentralWidget(contenedor)

        self._barra_estado = QStatusBar()
        self._barra_estado.setObjectName("barraEstado")
        self._barra_estado.setSizeGripEnabled(False)
        self._barra_estado.setFixedHeight(26)

        self._etiqueta_estado_listo = QLabel(self._tr("app.estado_listo", docs=0))
        self._etiqueta_estado_listo.setObjectName("textoBarraEstado")
        self._barra_estado.addWidget(self._etiqueta_estado_listo)

        etiqueta_version = QLabel(self._tr("app.version", version=VERSION_APP))
        etiqueta_version.setObjectName("textoBarraEstado")
        self._barra_estado.addPermanentWidget(etiqueta_version)

        self.setStatusBar(self._barra_estado)

    def _configurar_atajos(self) -> None:
        atajo_buscar = QShortcut(QKeySequence("Ctrl+F"), self)
        atajo_buscar.activated.connect(self._enfocar_buscador)

    def _enfocar_buscador(self) -> None:
        self._campo_busqueda.setFocus()
        self._campo_busqueda.selectAll()

    def _notificar_estado(self, mensaje: str, milisegundos: int = 4000) -> None:
        self._barra_estado.showMessage(mensaje, milisegundos)

    def _crear_barra_titulo(self) -> QFrame:
        barra = QFrame()
        barra.setObjectName("barraTitulo")
        barra.setFixedHeight(52)

        layout = QHBoxLayout(barra)
        layout.setContentsMargins(16, 6, 16, 6)
        layout.setSpacing(12)

        logo = QLabel("DS")
        logo.setObjectName("insigniaLogo")
        logo.setFixedSize(30, 30)
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout_marca = QVBoxLayout()
        layout_marca.setSpacing(0)
        titulo_logo = QLabel(self._tr("app.nombre"))
        titulo_logo.setObjectName("tituloLogo")
        subtitulo_logo = QLabel(self._tr("app.subtitulo"))
        subtitulo_logo.setObjectName("subtituloLogo")
        layout_marca.addWidget(titulo_logo)
        layout_marca.addWidget(subtitulo_logo)

        layout.addWidget(logo)
        layout.addLayout(layout_marca)
        layout.addSpacing(18)

        self._campo_busqueda = QLineEdit()
        self._campo_busqueda.setObjectName("campoBusqueda")
        self._campo_busqueda.setPlaceholderText(self._tr("app.buscar_placeholder"))
        self._campo_busqueda.setToolTip(self._tr("app.buscar_tooltip"))
        self._campo_busqueda.setClearButtonEnabled(True)
        self._campo_busqueda.setMaximumWidth(460)
        self._campo_busqueda.setMinimumWidth(220)
        self._campo_busqueda.returnPressed.connect(self._ejecutar_busqueda_global)
        self._campo_busqueda.textChanged.connect(self._al_cambiar_texto_busqueda)
        layout.addWidget(self._campo_busqueda, stretch=1)

        layout.addStretch()

        insignia_offline = QLabel(f"● {self._tr('app.modo_offline')}")
        insignia_offline.setObjectName("insigniaOffline")
        insignia_offline.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._boton_tema = QPushButton()
        self._boton_tema.setObjectName("botonTema")
        self._boton_tema.setCursor(Qt.CursorShape.PointingHandCursor)
        self._boton_tema.setToolTip(self._tr("app.tooltip_tema"))
        self._boton_tema.clicked.connect(self._alternar_tema)

        insignia_idioma = QLabel(self._idiomas.idioma_actual.upper())
        insignia_idioma.setObjectName("insigniaIdioma")
        insignia_idioma.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout.addWidget(insignia_offline)
        layout.addWidget(self._boton_tema)
        layout.addWidget(insignia_idioma)

        return barra

    def _crear_cinta_comandos(self) -> QFrame:
        cinta = QFrame()
        cinta.setObjectName("cintaComandos")
        cinta.setFixedHeight(92)

        layout = QHBoxLayout(cinta)
        layout.setContentsMargins(14, 7, 14, 7)
        layout.setSpacing(10)

        for indice_grupo, (clave_grupo, modulos) in enumerate(GRUPOS_CINTA):
            if indice_grupo > 0:
                separador = QFrame()
                separador.setObjectName("separadorCinta")
                separador.setFrameShape(QFrame.Shape.VLine)
                layout.addWidget(separador)

            layout_grupo = QVBoxLayout()
            layout_grupo.setContentsMargins(0, 0, 0, 0)
            layout_grupo.setSpacing(4)

            etiqueta_grupo = QLabel(self._tr(f"cinta.{clave_grupo}"))
            etiqueta_grupo.setObjectName("tituloGrupoCinta")
            layout_grupo.addWidget(etiqueta_grupo)

            layout_botones = QHBoxLayout()
            layout_botones.setContentsMargins(0, 0, 0, 0)
            layout_botones.setSpacing(4)

            for clave_modulo in modulos:
                boton = QToolButton()
                boton.setObjectName("botonCinta")
                boton.setText(self._tr(f"navegacion.{clave_modulo}"))
                boton.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
                boton.setIconSize(QSize(22, 22))
                boton.setMinimumWidth(78)
                boton.setFixedHeight(58)
                boton.setCursor(Qt.CursorShape.PointingHandCursor)
                boton.setProperty("activo", False)
                boton.clicked.connect(
                    lambda checked=False, c=clave_modulo: self._cambiar_vista(c)
                )
                self._botones_cinta[clave_modulo] = boton
                layout_botones.addWidget(boton)

            layout_grupo.addLayout(layout_botones)
            layout.addLayout(layout_grupo)

        layout.addStretch()
        return cinta

    def _crear_panel_explorador(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("panelExplorador")
        panel.setMinimumWidth(190)
        panel.setMaximumWidth(320)

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(10, 12, 10, 10)
        layout.setSpacing(8)

        titulo = QLabel(self._tr("explorador.titulo"))
        titulo.setObjectName("tituloExplorador")
        layout.addWidget(titulo)

        self._arbol_explorador = QTreeWidget()
        self._arbol_explorador.setObjectName("arbolExplorador")
        self._arbol_explorador.setHeaderHidden(True)
        self._arbol_explorador.setIndentation(14)
        self._arbol_explorador.itemClicked.connect(self._al_seleccionar_explorador)
        self._arbol_explorador.itemExpanded.connect(
            lambda item: self._guardar_expansion_explorador(item, True)
        )
        self._arbol_explorador.itemCollapsed.connect(
            lambda item: self._guardar_expansion_explorador(item, False)
        )

        layout.addWidget(self._arbol_explorador, stretch=1)
        return panel

    def _guardar_expansion_explorador(
        self,
        item: QTreeWidgetItem,
        expandido: bool,
    ) -> None:
        clave_seccion = item.data(0, Qt.ItemDataRole.UserRole + 1)
        if isinstance(clave_seccion, str):
            self._expansion_explorador[clave_seccion] = expandido

    def _crear_panel_workspace(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("panelWorkspace")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self._pila_vistas = QStackedWidget()
        self._indices_vistas["inicio"] = self._pila_vistas.addWidget(
            self._crear_vista_inicio()
        )

        for _, modulos in GRUPOS_CINTA:
            for clave in modulos:
                if clave == "inicio":
                    continue
                self._indices_vistas[clave] = self._pila_vistas.addWidget(
                    self._crear_vista_modulo_base(clave)
                )

        layout.addWidget(self._pila_vistas, stretch=1)
        return panel

    def _crear_vista_inicio(self) -> QWidget:
        pagina = QWidget()
        pagina.setObjectName("paginaContenido")
        layout = QVBoxLayout(pagina)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)

        barra_acciones = QFrame()
        barra_acciones.setObjectName("barraAcciones")
        layout_acciones = QHBoxLayout(barra_acciones)
        layout_acciones.setContentsMargins(16, 12, 16, 12)
        layout_acciones.setSpacing(12)

        layout_titulos = QVBoxLayout()
        layout_titulos.setSpacing(2)
        titulo = QLabel(self._tr("espacio.titulo_inicio"))
        titulo.setObjectName("tituloVista")
        self._etiqueta_subtitulo_inicio = QLabel(self._tr("espacio.subtitulo_inicio"))
        self._etiqueta_subtitulo_inicio.setObjectName("subtituloVista")
        layout_titulos.addWidget(titulo)
        layout_titulos.addWidget(self._etiqueta_subtitulo_inicio)
        layout_acciones.addLayout(layout_titulos, stretch=1)

        self._etiqueta_metrica_resumen = QLabel(
            self._tr(
                "espacio.metrica_resumen",
                docs=0,
                ocr=0,
                pendientes=0,
                respaldo=self._tr("espacio.sin_respaldo"),
            )
        )
        self._etiqueta_metrica_resumen.setObjectName("metricaResumen")
        layout_acciones.addWidget(self._etiqueta_metrica_resumen)

        btn_importar = QPushButton(self._tr("espacio.btn_importar"))
        btn_importar.setObjectName("botonPrimario")
        btn_importar.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_importar.clicked.connect(
            lambda: self._registrar_accion_pendiente(self._tr("espacio.btn_importar"))
        )

        btn_ocr = QPushButton(self._tr("espacio.btn_ocr"))
        btn_ocr.setObjectName("botonSecundario")
        btn_ocr.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_ocr.clicked.connect(
            lambda: self._registrar_accion_pendiente(self._tr("espacio.btn_ocr"))
        )

        layout_acciones.addWidget(btn_importar)
        layout_acciones.addWidget(btn_ocr)
        layout.addWidget(barra_acciones)

        if not self._configuracion.get("ruta_tesseract", ""):
            aviso = QFrame()
            aviso.setObjectName("avisoTesseract")
            layout_aviso = QHBoxLayout(aviso)
            layout_aviso.setContentsMargins(14, 9, 14, 9)
            etiqueta_aviso = QLabel(self._tr("espacio.aviso_tesseract_inicio"))
            etiqueta_aviso.setObjectName("textoAvisoTesseract")
            etiqueta_aviso.setWordWrap(True)
            layout_aviso.addWidget(etiqueta_aviso)
            layout.addWidget(aviso)

        panel_tabla = QFrame()
        panel_tabla.setObjectName("panelTabla")
        layout_tabla = QVBoxLayout(panel_tabla)
        layout_tabla.setContentsMargins(0, 0, 0, 0)
        layout_tabla.setSpacing(0)

        self._tabla_documentos = QTableWidget(0, 5)
        self._tabla_documentos.setObjectName("tablaDocumentos")
        self._tabla_documentos.setHorizontalHeaderLabels(
            [
                self._tr("espacio.col_documento"),
                self._tr("espacio.col_categoria"),
                self._tr("espacio.col_estado"),
                self._tr("espacio.col_exportacion"),
                self._tr("espacio.col_fecha"),
            ]
        )
        self._tabla_documentos.verticalHeader().setVisible(False)
        self._tabla_documentos.verticalHeader().setDefaultSectionSize(32)
        self._tabla_documentos.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self._tabla_documentos.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        cabecera = self._tabla_documentos.horizontalHeader()
        cabecera.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        cabecera.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        cabecera.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        cabecera.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        cabecera.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)

        self._aviso_tabla_vacia = QLabel(self._tr("espacio.tabla_vacia"))
        self._aviso_tabla_vacia.setObjectName("avisoTablaVacia")
        self._aviso_tabla_vacia.setWordWrap(True)

        layout_tabla.addWidget(self._tabla_documentos, stretch=1)
        layout_tabla.addWidget(self._aviso_tabla_vacia)
        layout.addWidget(panel_tabla, stretch=1)

        return pagina

    def _crear_panel_entorno(self) -> QFrame:
        panel_entorno = QFrame()
        panel_entorno.setObjectName("panelEntorno")
        layout_entorno = QVBoxLayout(panel_entorno)
        layout_entorno.setContentsMargins(20, 16, 20, 16)
        layout_entorno.setSpacing(10)

        titulo_entorno = QLabel(self._tr("espacio.entorno_titulo"))
        titulo_entorno.setObjectName("tituloSeccion")
        layout_entorno.addWidget(titulo_entorno)

        grilla = QGridLayout()
        grilla.setHorizontalSpacing(22)
        grilla.setVerticalSpacing(8)

        ruta_tess = self._configuracion.get("ruta_tesseract", "")
        if ruta_tess:
            texto_tess = self._tr("espacio.tesseract_ok", ruta=ruta_tess)
            estilo_tess = "valorEstadoOk"
        else:
            texto_tess = self._tr("espacio.tesseract_falta")
            estilo_tess = "valorEstadoAviso"

        self._etiqueta_valor_tema = QLabel()
        self._etiqueta_valor_tema.setObjectName("valorEstado")

        self._etiqueta_valor_bd = QLabel()
        if self._almacen is not None:
            motor = self._tr(
                "espacio.base_datos_fts5"
                if self._almacen.fts5_activo
                else "espacio.base_datos_basica"
            )
            self._etiqueta_valor_bd.setText(
                self._tr(
                    "espacio.base_datos_ok",
                    motor=motor,
                    ruta=str(self._almacen.ruta_bd),
                )
            )
            self._etiqueta_valor_bd.setObjectName("valorEstadoOk")
        else:
            self._etiqueta_valor_bd.setText(
                self._tr("espacio.base_datos_error", error=self._error_bd)
            )
            self._etiqueta_valor_bd.setObjectName("valorEstadoAviso")

        filas = (
            (self._tr("espacio.carpeta_datos"), str(RUTA_DATOS_LOCALES), "valorEstado"),
            (self._tr("espacio.tesseract"), texto_tess, estilo_tess),
            (self._tr("espacio.idioma"), self._idiomas.idioma_actual.upper(), "valorEstado"),
            (self._tr("espacio.tema"), self._etiqueta_valor_tema, None),
            (self._tr("espacio.base_datos"), self._etiqueta_valor_bd, None),
        )

        for fila, (clave_txt, valor_o_widget, estilo) in enumerate(filas):
            lbl_c = QLabel(clave_txt)
            lbl_c.setObjectName("claveEstado")
            if isinstance(valor_o_widget, QLabel):
                lbl_v = valor_o_widget
            else:
                lbl_v = QLabel(valor_o_widget)
                lbl_v.setObjectName(estilo or "valorEstado")
            lbl_v.setWordWrap(True)
            lbl_v.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            grilla.addWidget(lbl_c, fila, 0)
            grilla.addWidget(lbl_v, fila, 1)

        grilla.setColumnStretch(1, 1)
        layout_entorno.addLayout(grilla)
        return panel_entorno

    def _crear_vista_modulo_base(self, clave: str) -> QWidget:
        pagina = QWidget()
        pagina.setObjectName("paginaContenido")
        layout = QVBoxLayout(pagina)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)

        barra_acciones = QFrame()
        barra_acciones.setObjectName("barraAcciones")
        layout_acciones = QHBoxLayout(barra_acciones)
        layout_acciones.setContentsMargins(16, 12, 16, 12)
        layout_acciones.setSpacing(12)

        layout_titulos = QVBoxLayout()
        layout_titulos.setSpacing(2)
        titulo = QLabel(self._tr(f"modulos.{clave}.titulo"))
        titulo.setObjectName("tituloVista")
        subtitulo = QLabel(self._tr(f"modulos.{clave}.subtitulo"))
        subtitulo.setObjectName("subtituloVista")
        layout_titulos.addWidget(titulo)
        layout_titulos.addWidget(subtitulo)
        layout_acciones.addLayout(layout_titulos, stretch=1)

        insignia_etapa = QLabel(self._tr(f"modulos.{clave}.etapa"))
        insignia_etapa.setObjectName("insigniaEtapa")
        insignia_etapa.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        layout_acciones.addWidget(insignia_etapa)
        layout.addWidget(barra_acciones)

        panel = QFrame()
        panel.setObjectName("panelModulo")
        layout_p = QVBoxLayout(panel)
        layout_p.setContentsMargins(20, 18, 20, 18)
        layout_p.setSpacing(12)

        descripcion = QLabel(self._tr(f"modulos.{clave}.descripcion"))
        descripcion.setObjectName("textoModulo")
        descripcion.setWordWrap(True)
        layout_p.addWidget(descripcion)

        if clave == "busqueda":
            self._etiqueta_consulta_busqueda = QLabel()
            self._etiqueta_consulta_busqueda.setObjectName("barraBusquedaModulo")
            self._etiqueta_consulta_busqueda.setWordWrap(True)
            self._etiqueta_consulta_busqueda.setVisible(False)
            layout_p.addWidget(self._etiqueta_consulta_busqueda)

        layout.addWidget(panel)

        if clave == "configuracion":
            layout.addWidget(self._crear_panel_entorno())

        layout.addStretch()
        return pagina

    def refrescar_datos(self) -> int:
        """Recarga métricas, explorador y tabla desde SQLite."""
        if self._almacen is None:
            return 0
        try:
            resumen = self._almacen.obtener_resumen_inicio()
        except sqlite3.Error as error:
            self._notificar_estado(
                self._tr("espacio.base_datos_error", error=str(error)),
                6000,
            )
            return 0

        self._total_documentos = resumen["total_documentos"]
        texto_respaldo = (
            str(resumen["ultimo_respaldo"])[:16]
            if resumen["ultimo_respaldo"]
            else self._tr("espacio.sin_respaldo")
        )
        self._etiqueta_metrica_resumen.setText(
            self._tr(
                "espacio.metrica_resumen",
                docs=resumen["total_documentos"],
                ocr=resumen["procesados_ocr"],
                pendientes=resumen["sin_ocr"],
                respaldo=texto_respaldo,
            )
        )
        self._etiqueta_estado_listo.setText(
            self._tr("app.estado_listo", docs=resumen["total_documentos"])
        )

        self._reconstruir_explorador(resumen)
        return self._cargar_tabla_documentos()

    def _reconstruir_explorador(self, resumen: dict[str, Any]) -> None:
        self._arbol_explorador.blockSignals(True)
        self._arbol_explorador.clear()

        hijos_biblioteca = [
            (
                self._tr("explorador.todos", n=resumen["total_documentos"]),
                ("rapido", "todos"),
            ),
            (
                self._tr("explorador.recientes", n=resumen["recientes"]),
                ("rapido", "recientes"),
            ),
            (
                self._tr("explorador.sin_ocr", n=resumen["sin_ocr"]),
                ("rapido", "sin_ocr"),
            ),
            (
                self._tr("explorador.sin_exportar", n=resumen["sin_exportar"]),
                ("rapido", "sin_exportar"),
            ),
            (
                self._tr("explorador.incidencias", n=resumen["incidencias"]),
                ("rapido", "incidencias"),
            ),
        ]
        hijos_categorias = [
            (f"{cat['nombre']} ({cat['cantidad']})", ("categoria", int(cat["id"])))
            for cat in resumen["categorias"]
        ]
        hijos_etiquetas = [
            (f"{et['nombre']} ({et['cantidad']})", ("etiqueta", int(et["id"])))
            for et in resumen["etiquetas"]
        ]

        secciones = (
            ("biblioteca", self._tr("explorador.biblioteca"), hijos_biblioteca),
            ("categorias", self._tr("explorador.categorias"), hijos_categorias),
            ("etiquetas", self._tr("explorador.etiquetas"), hijos_etiquetas),
        )

        item_seleccionado: QTreeWidgetItem | None = None
        for clave_seccion, titulo_raiz, hijos in secciones:
            raiz = QTreeWidgetItem([titulo_raiz])
            raiz.setFlags(raiz.flags() & ~Qt.ItemFlag.ItemIsSelectable)
            raiz.setData(0, Qt.ItemDataRole.UserRole + 1, clave_seccion)

            if not hijos:
                vacio = QTreeWidgetItem([self._tr("explorador.sin_elementos")])
                vacio.setFlags(vacio.flags() & ~Qt.ItemFlag.ItemIsSelectable)
                raiz.addChild(vacio)
            else:
                for texto_hijo, data_filtro in hijos:
                    hijo = QTreeWidgetItem([texto_hijo])
                    hijo.setData(0, Qt.ItemDataRole.UserRole, data_filtro)
                    raiz.addChild(hijo)
                    if data_filtro == self._filtro_activo:
                        item_seleccionado = hijo

            self._arbol_explorador.addTopLevelItem(raiz)
            raiz.setExpanded(self._expansion_explorador.get(clave_seccion, False))

        if item_seleccionado is None:
            self._filtro_activo = FILTRO_POR_DEFECTO
            raiz_bib = self._arbol_explorador.topLevelItem(0)
            if raiz_bib is not None and raiz_bib.childCount() > 0:
                item_seleccionado = raiz_bib.child(0)

        if item_seleccionado is not None:
            self._arbol_explorador.setCurrentItem(item_seleccionado)
            self._etiqueta_filtro_activo = item_seleccionado.text(0)

        self._arbol_explorador.blockSignals(False)

    def _cargar_tabla_documentos(self) -> int:
        if self._almacen is None:
            return 0

        tipo_filtro, valor_filtro = self._filtro_activo
        filtro_rapido: str | None = None
        categoria_id: int | None = None
        etiqueta_id: int | None = None

        if tipo_filtro == "rapido" and valor_filtro != "todos":
            filtro_rapido = str(valor_filtro)
        elif tipo_filtro == "categoria":
            categoria_id = int(valor_filtro)
        elif tipo_filtro == "etiqueta":
            etiqueta_id = int(valor_filtro)

        try:
            documentos = self._almacen.documentos.listar(
                filtro_rapido=filtro_rapido,
                categoria_id=categoria_id,
                etiqueta_id=etiqueta_id,
                texto_busqueda=self._consulta_activa,
            )
        except sqlite3.Error as error:
            self._notificar_estado(
                self._tr("espacio.base_datos_error", error=str(error)),
                6000,
            )
            return 0

        self._tabla_documentos.setRowCount(len(documentos))
        for fila, doc in enumerate(documentos):
            item_titulo = QTableWidgetItem(str(doc["titulo"]))
            item_titulo.setData(Qt.ItemDataRole.UserRole, int(doc["id"]))
            item_titulo.setToolTip(str(doc["nombre_archivo"]))

            nombre_categoria = (
                str(doc["categoria_nombre"])
                if doc.get("categoria_nombre")
                else self._tr("espacio.sin_categoria")
            )
            item_categoria = QTableWidgetItem(nombre_categoria)
            item_ocr = QTableWidgetItem(self._tr(f"espacio.ocr_{doc['estado_ocr']}"))
            item_exp = QTableWidgetItem(
                self._tr(f"espacio.exp_{doc['estado_exportacion']}")
            )
            item_fecha = QTableWidgetItem(str(doc["actualizado_en"])[:16])

            self._tabla_documentos.setItem(fila, 0, item_titulo)
            self._tabla_documentos.setItem(fila, 1, item_categoria)
            self._tabla_documentos.setItem(fila, 2, item_ocr)
            self._tabla_documentos.setItem(fila, 3, item_exp)
            self._tabla_documentos.setItem(fila, 4, item_fecha)

        self._actualizar_subtitulo_inicio(len(documentos))

        if documentos:
            self._aviso_tabla_vacia.setVisible(False)
        else:
            hay_filtro = self._filtro_activo != FILTRO_POR_DEFECTO or bool(
                self._consulta_activa
            )
            clave_aviso = (
                "espacio.tabla_sin_resultados"
                if (hay_filtro and self._total_documentos > 0) or self._consulta_activa
                else "espacio.tabla_vacia"
            )
            self._aviso_tabla_vacia.setText(self._tr(clave_aviso))
            self._aviso_tabla_vacia.setVisible(True)

        return len(documentos)

    def _actualizar_subtitulo_inicio(self, cantidad: int) -> None:
        tiene_filtro = self._filtro_activo != FILTRO_POR_DEFECTO
        if self._consulta_activa and tiene_filtro:
            texto = self._tr(
                "espacio.subtitulo_filtro_busqueda",
                filtro=self._etiqueta_filtro_activo,
                consulta=self._consulta_activa,
                cantidad=cantidad,
            )
        elif self._consulta_activa:
            texto = self._tr(
                "espacio.subtitulo_busqueda",
                consulta=self._consulta_activa,
                cantidad=cantidad,
            )
        elif tiene_filtro:
            texto = self._tr(
                "espacio.subtitulo_filtro",
                filtro=self._etiqueta_filtro_activo,
            )
        else:
            texto = self._tr("espacio.subtitulo_inicio")
        self._etiqueta_subtitulo_inicio.setText(texto)

    def _alternar_tema(self) -> None:
        nuevo_tema = "oscuro" if self._tema_actual == "claro" else "claro"
        instancia = QApplication.instance()
        if not isinstance(instancia, QApplication):
            return
        if not aplicar_tema(instancia, nuevo_tema):
            return

        self._tema_actual = nuevo_tema
        self._configuracion["tema"] = nuevo_tema
        guardar_configuracion(self._configuracion)
        self._actualizar_controles_tema()

        nombre_tema = self._tr(
            "espacio.tema_oscuro" if nuevo_tema == "oscuro" else "espacio.tema_claro"
        )
        self._notificar_estado(self._tr("app.estado_tema", tema=nombre_tema))

    def _actualizar_controles_tema(self) -> None:
        if self._tema_actual == "oscuro":
            self._boton_tema.setText(self._tr("app.cambiar_a_claro"))
            self._etiqueta_valor_tema.setText(self._tr("espacio.tema_oscuro"))
        else:
            self._boton_tema.setText(self._tr("app.cambiar_a_oscuro"))
            self._etiqueta_valor_tema.setText(self._tr("espacio.tema_claro"))
        self._actualizar_iconos_cinta()

    def _actualizar_iconos_cinta(self) -> None:
        paleta = COLORES_ICONOS.get(self._tema_actual, COLORES_ICONOS["claro"])
        for clave, boton in self._botones_cinta.items():
            es_activo = clave == self._vista_actual
            color = paleta["activo"] if es_activo else paleta["inactivo"]
            boton.setIcon(crear_icono(clave, color, 22))

    def _cambiar_vista(self, clave: str, mostrar_estado: bool = True) -> None:
        indice = self._indices_vistas.get(clave)
        if indice is None:
            return

        self._vista_actual = clave
        self._pila_vistas.setCurrentIndex(indice)

        for nombre_boton, boton in self._botones_cinta.items():
            es_activo = nombre_boton == clave
            boton.setProperty("activo", es_activo)
            boton.style().unpolish(boton)
            boton.style().polish(boton)

        self._actualizar_iconos_cinta()
        if mostrar_estado:
            self._notificar_estado(
                self._tr("app.estado_vista", vista=self._tr(f"navegacion.{clave}"))
            )

    def _al_seleccionar_explorador(self, item: QTreeWidgetItem) -> None:
        data_filtro = item.data(0, Qt.ItemDataRole.UserRole)
        if not data_filtro:
            return
        self._filtro_activo = data_filtro
        self._etiqueta_filtro_activo = item.text(0)
        self._cargar_tabla_documentos()
        self._notificar_estado(self._tr("app.estado_filtro", filtro=item.text(0)))
        if self._vista_actual != "inicio":
            self._cambiar_vista("inicio", mostrar_estado=False)

    def _ejecutar_busqueda_global(self) -> None:
        consulta = self._campo_busqueda.text().strip()
        self._consulta_activa = consulta
        cantidad = self._cargar_tabla_documentos()
        self._cambiar_vista("inicio", mostrar_estado=False)

        if consulta:
            self._etiqueta_consulta_busqueda.setText(
                self._tr(
                    "espacio.busqueda_activa",
                    consulta=consulta,
                    cantidad=cantidad,
                )
            )
            self._etiqueta_consulta_busqueda.setVisible(True)
            self._notificar_estado(
                self._tr(
                    "app.estado_resultados",
                    cantidad=cantidad,
                    consulta=consulta,
                )
            )
        else:
            self._etiqueta_consulta_busqueda.setVisible(False)
            self._notificar_estado(
                self._tr("app.estado_listo", docs=self._total_documentos)
            )

    def _al_cambiar_texto_busqueda(self, texto: str) -> None:
        if not texto.strip() and self._consulta_activa:
            self._consulta_activa = ""
            self._etiqueta_consulta_busqueda.setVisible(False)
            self._cargar_tabla_documentos()
            self._notificar_estado(
                self._tr("app.estado_listo", docs=self._total_documentos)
            )

    def _registrar_accion_pendiente(self, nombre_accion: str) -> None:
        self._notificar_estado(
            self._tr("app.estado_accion_pendiente", accion=nombre_accion)
        )