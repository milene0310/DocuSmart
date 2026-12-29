"""Gestor de internacionalización (i18n) basado en archivos JSON para DocuSmart."""

import json
from typing import Any

from configuracion.ajustes import IDIOMA_POR_DEFECTO, RUTA_TRADUCCIONES


class GestorIdiomas:
    """Carga archivos de traducción y resuelve textos mediante claves con punto."""

    def __init__(self, idioma_inicial: str = IDIOMA_POR_DEFECTO) -> None:
        self._respaldo = self._cargar_archivo(IDIOMA_POR_DEFECTO)
        self._idioma_actual = IDIOMA_POR_DEFECTO
        self._textos = self._respaldo
        self.cambiar_idioma(idioma_inicial)

    @property
    def idioma_actual(self) -> str:
        """Devuelve el código de idioma actualmente cargado."""
        return self._idioma_actual

    def idiomas_disponibles(self) -> list[str]:
        """Lista los códigos de idioma que ya cuentan con archivo JSON en traducciones/."""
        if not RUTA_TRADUCCIONES.exists():
            return []
        return sorted(archivo.stem for archivo in RUTA_TRADUCCIONES.glob("*.json"))

    def _cargar_archivo(self, codigo: str) -> dict[str, Any]:
        ruta = RUTA_TRADUCCIONES / f"{codigo}.json"
        if not ruta.exists():
            return {}
        try:
            datos = json.loads(ruta.read_text(encoding="utf-8"))
            return datos if isinstance(datos, dict) else {}
        except (OSError, json.JSONDecodeError):
            return {}

    def cambiar_idioma(self, codigo: str) -> bool:
        """Cambia el idioma activo si existe su archivo; en caso contrario mantiene el respaldo."""
        datos = self._cargar_archivo(codigo)
        if datos:
            self._idioma_actual = codigo
            self._textos = datos
            return True
        self._idioma_actual = IDIOMA_POR_DEFECTO
        self._textos = self._respaldo
        return False

    @staticmethod
    def _buscar_clave(diccionario: dict[str, Any], clave: str) -> str | None:
        actual: Any = diccionario
        for parte in clave.split("."):
            if not isinstance(actual, dict) or parte not in actual:
                return None
            actual = actual[parte]
        return actual if isinstance(actual, str) else None

    def traducir(self, clave: str, **parametros: Any) -> str:
        """Resuelve una clave (ej. 'inicio.titulo') y aplica formato opcional."""
        texto = self._buscar_clave(self._textos, clave)
        if texto is None:
            texto = self._buscar_clave(self._respaldo, clave)
        if texto is None:
            return clave

        if parametros:
            try:
                return texto.format(**parametros)
            except (KeyError, ValueError):
                return texto
        return texto