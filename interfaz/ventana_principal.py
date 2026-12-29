"""Ventana principal de DocuSmart: cinta de comandos (Ribbon), explorador y barra de estado."""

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
    """Shell de escritorio tipo Cinta (Ribbon) con árbol explorador y barra de estado fina."""

    def __init__(self, idiomas: GestorIdiomas, configuracion: dict[str, str]) -> None:
        super().__init__()
        self._idiomas = idiomas
        self._configuracion = configuracion
        self._tema_actual = configuracion.get("tema", TEMA_POR_DEFECTO)
        self._vista_actual = "inicio"
        self._botones_cinta: dict[str, QToolButton] = {}
        self._indices_vistas: dict[str, int] = {}

        self.setWindowTitle(self._tr("app.nombre"))
        self.setMinimumSize(1024, 650)
        self.resize(1260, 760)

        self._construir_interfaz()
        self._configurar_atajos()
        self._actualizar_controles_tema()
        self._cambiar_vista("inicio", mostrar_estado=False)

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

        etiqueta_listo = QLabel(self._tr("app.estado_listo", docs=0))
        etiqueta_listo.setObjectName("textoBarraEstado")
        self._barra_estado.addWidget(etiqueta_listo)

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

        estructura = (
            (
                self._tr("explorador.biblioteca"),
                True,
                (
                    ("todos", self._tr("explorador.todos")),
                    ("recientes", self._tr("explorador.recientes")),
                    ("sin_ocr", self._tr("explorador.sin_ocr")),
                    ("incidencias", self._tr("explorador.incidencias")),
                ),
            ),
            (
                self._tr("explorador.categorias"),
                True,
                (
                    ("facturas", self._tr("explorador.facturas")),
                    ("contratos", self._tr("explorador.contratos")),
                    ("comprobantes", self._tr("explorador.comprobantes")),
                ),
            ),
            (
                self._tr("explorador.etiquetas"),
                False,
                (
                    ("urgente", self._tr("explorador.urgente")),
                    ("revisado", self._tr("explorador.revisado")),
                ),
            ),
        )

        for titulo_raiz, expandido, hijos in estructura:
            raiz = QTreeWidgetItem([titulo_raiz])
            raiz.setFlags(raiz.flags() & ~Qt.ItemFlag.ItemIsSelectable)
            for clave_filtro, texto_hijo in hijos:
                hijo = QTreeWidgetItem([texto_hijo])
                hijo.setData(0, Qt.ItemDataRole.UserRole, clave_filtro)
                raiz.addChild(hijo)
            self._arbol_explorador.addTopLevelItem(raiz)
            raiz.setExpanded(expandido)

        layout.addWidget(self._arbol_explorador, stretch=1)
        return panel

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

        # Barra superior de acciones del espacio de trabajo
        barra_acciones = QFrame()
        barra_acciones.setObjectName("barraAcciones")
        layout_acciones = QHBoxLayout(barra_acciones)
        layout_acciones.setContentsMargins(16, 12, 16, 12)
        layout_acciones.setSpacing(12)

        layout_titulos = QVBoxLayout()
        layout_titulos.setSpacing(2)
        titulo = QLabel(self._tr("espacio.titulo_inicio"))
        titulo.setObjectName("tituloVista")
        subtitulo = QLabel(self._tr("espacio.subtitulo_inicio"))
        subtitulo.setObjectName("subtituloVista")
        layout_titulos.addWidget(titulo)
        layout_titulos.addWidget(subtitulo)
        layout_acciones.addLayout(layout_titulos, stretch=1)

        metrica = QLabel(
            self._tr(
                "espacio.metrica_resumen",
                docs=0,
                ocr=0,
                pendientes=0,
                respaldo=self._tr("espacio.sin_respaldo"),
            )
        )
        metrica.setObjectName("metricaResumen")
        layout_acciones.addWidget(metrica)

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

        # Aviso discreto solo si falta Tesseract OCR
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

        # Tabla principal ocupando todo el alto disponible
        panel_tabla = QFrame()
        panel_tabla.setObjectName("panelTabla")
        layout_tabla = QVBoxLayout(panel_tabla)
        layout_tabla.setContentsMargins(0, 0, 0, 0)
        layout_tabla.setSpacing(0)

        self._tabla_documentos = QTableWidget(0, 4)
        self._tabla_documentos.setObjectName("tablaDocumentos")
        self._tabla_documentos.setHorizontalHeaderLabels(
            [
                self._tr("espacio.col_documento"),
                self._tr("espacio.col_categoria"),
                self._tr("espacio.col_estado"),
                self._tr("espacio.col_fecha"),
            ]
        )
        self._tabla_documentos.verticalHeader().setVisible(False)
        self._tabla_documentos.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._tabla_documentos.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        cabecera = self._tabla_documentos.horizontalHeader()
        cabecera.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        cabecera.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        cabecera.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        cabecera.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)

        aviso_vacio = QLabel(self._tr("espacio.tabla_vacia"))
        aviso_vacio.setObjectName("avisoTablaVacia")
        aviso_vacio.setWordWrap(True)

        layout_tabla.addWidget(self._tabla_documentos, stretch=1)
        layout_tabla.addWidget(aviso_vacio)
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

        filas = (
            (self._tr("espacio.carpeta_datos"), str(RUTA_DATOS_LOCALES), "valorEstado"),
            (self._tr("espacio.tesseract"), texto_tess, estilo_tess),
            (self._tr("espacio.idioma"), self._idiomas.idioma_actual.upper(), "valorEstado"),
            (self._tr("espacio.tema"), self._etiqueta_valor_tema, None),
            (
                self._tr("espacio.base_datos"),
                self._tr("espacio.base_datos_pendiente"),
                "valorEstadoAviso",
            ),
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
        clave_filtro = item.data(0, Qt.ItemDataRole.UserRole)
        if not clave_filtro:
            return
        self._notificar_estado(self._tr("app.estado_filtro", filtro=item.text(0)))
        if self._vista_actual != "inicio":
            self._cambiar_vista("inicio", mostrar_estado=False)

    def _ejecutar_busqueda_global(self) -> None:
        consulta = self._campo_busqueda.text().strip()
        if not consulta:
            return
        self._cambiar_vista("busqueda", mostrar_estado=False)
        self._etiqueta_consulta_busqueda.setText(
            self._tr("espacio.busqueda_activa", consulta=consulta)
        )
        self._etiqueta_consulta_busqueda.setVisible(True)
        self._notificar_estado(self._tr("app.estado_busqueda", consulta=consulta))

    def _registrar_accion_pendiente(self, nombre_accion: str) -> None:
        self._notificar_estado(
            self._tr("app.estado_accion_pendiente", accion=nombre_accion)
        )