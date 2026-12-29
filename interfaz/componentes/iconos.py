"""Generador de íconos vectoriales nativos con QPainter para la interfaz de DocuSmart."""

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap, QPolygonF


def crear_icono(nombre: str, color_hex: str, tamano: int = 22) -> QIcon:
    """Dibuja un ícono lineal minimalista en una grilla lógica de 24x24 (escalado 2x)."""
    escala_dpi = 2
    lienzo = QPixmap(tamano * escala_dpi, tamano * escala_dpi)
    lienzo.setDevicePixelRatio(escala_dpi)
    lienzo.fill(Qt.GlobalColor.transparent)

    pintor = QPainter(lienzo)
    pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
    pintor.scale(tamano / 24.0, tamano / 24.0)

    pluma = QPen(QColor(color_hex), 1.8)
    pluma.setCapStyle(Qt.PenCapStyle.RoundCap)
    pluma.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    pintor.setPen(pluma)
    pintor.setBrush(Qt.BrushStyle.NoBrush)

    if nombre == "inicio":
        techo = QPolygonF([QPointF(3.5, 11.2), QPointF(12, 3.8), QPointF(20.5, 11.2)])
        pintor.drawPolyline(techo)
        cuerpo = QPolygonF(
            [
                QPointF(5.8, 9.6),
                QPointF(5.8, 20.0),
                QPointF(18.2, 20.0),
                QPointF(18.2, 9.6),
            ]
        )
        pintor.drawPolyline(cuerpo)
        pintor.drawRect(QRectF(10.0, 14.0, 4.0, 6.0))

    elif nombre == "documentos":
        hoja = QPolygonF(
            [
                QPointF(6.0, 3.2),
                QPointF(14.5, 3.2),
                QPointF(18.5, 7.2),
                QPointF(18.5, 20.8),
                QPointF(6.0, 20.8),
            ]
        )
        pintor.drawPolygon(hoja)
        doblez = QPolygonF(
            [QPointF(14.5, 3.2), QPointF(14.5, 7.2), QPointF(18.5, 7.2)]
        )
        pintor.drawPolyline(doblez)
        pintor.drawLine(QPointF(9.0, 12.0), QPointF(15.5, 12.0))
        pintor.drawLine(QPointF(9.0, 15.6), QPointF(15.5, 15.6))

    elif nombre == "busqueda":
        pintor.drawEllipse(QRectF(4.0, 4.0, 11.5, 11.5))
        pintor.drawLine(QPointF(14.0, 14.0), QPointF(20.0, 20.0))

    elif nombre == "ocr":
        esquinas = (
            [QPointF(4.0, 8.2), QPointF(4.0, 4.0), QPointF(8.2, 4.0)],
            [QPointF(15.8, 4.0), QPointF(20.0, 4.0), QPointF(20.0, 8.2)],
            [QPointF(4.0, 15.8), QPointF(4.0, 20.0), QPointF(8.2, 20.0)],
            [QPointF(15.8, 20.0), QPointF(20.0, 20.0), QPointF(20.0, 15.8)],
        )
        for puntos in esquinas:
            pintor.drawPolyline(QPolygonF(puntos))
        pintor.drawLine(QPointF(8.2, 8.6), QPointF(15.8, 8.6))
        pintor.drawLine(QPointF(6.8, 12.0), QPointF(17.2, 12.0))
        pintor.drawLine(QPointF(8.2, 15.4), QPointF(13.6, 15.4))

    elif nombre == "automatizacion":
        rayo = QPolygonF(
            [
                QPointF(13.5, 3.0),
                QPointF(5.6, 13.4),
                QPointF(11.4, 13.4),
                QPointF(10.5, 21.0),
                QPointF(18.4, 10.6),
                QPointF(12.6, 10.6),
            ]
        )
        pintor.drawPolygon(rayo)

    elif nombre == "reportes":
        pintor.drawLine(QPointF(3.5, 20.0), QPointF(20.5, 20.0))
        pintor.drawRect(QRectF(5.8, 13.0, 3.2, 7.0))
        pintor.drawRect(QRectF(10.4, 8.4, 3.2, 11.6))
        pintor.drawRect(QRectF(15.0, 4.6, 3.2, 15.4))

    elif nombre == "conversor":
        pintor.drawLine(QPointF(4.0, 8.4), QPointF(19.2, 8.4))
        pintor.drawPolyline(
            QPolygonF([QPointF(15.6, 5.0), QPointF(19.2, 8.4), QPointF(15.6, 11.8)])
        )
        pintor.drawLine(QPointF(20.0, 15.6), QPointF(4.8, 15.6))
        pintor.drawPolyline(
            QPolygonF([QPointF(8.4, 12.2), QPointF(4.8, 15.6), QPointF(8.4, 19.0)])
        )

    elif nombre == "respaldos":
        pintor.drawEllipse(QRectF(5.0, 4.0, 14.0, 4.6))
        pintor.drawLine(QPointF(5.0, 6.3), QPointF(5.0, 17.7))
        pintor.drawLine(QPointF(19.0, 6.3), QPointF(19.0, 17.7))
        pintor.drawArc(QRectF(5.0, 10.0, 14.0, 4.6), 180 * 16, 180 * 16)
        pintor.drawArc(QRectF(5.0, 15.4, 14.0, 4.6), 180 * 16, 180 * 16)

    elif nombre == "configuracion":
        pintor.drawEllipse(QRectF(7.2, 7.2, 9.6, 9.6))
        pintor.drawEllipse(QRectF(9.8, 9.8, 4.4, 4.4))
        pluma_diente = QPen(QColor(color_hex), 2.3)
        pluma_diente.setCapStyle(Qt.PenCapStyle.RoundCap)
        pintor.setPen(pluma_diente)
        for indice in range(8):
            angulo = math.radians(indice * 45)
            x1 = 12.0 + math.cos(angulo) * 5.2
            y1 = 12.0 + math.sin(angulo) * 5.2
            x2 = 12.0 + math.cos(angulo) * 8.4
            y2 = 12.0 + math.sin(angulo) * 8.4
            pintor.drawLine(QPointF(x1, y1), QPointF(x2, y2))

    pintor.end()
    return QIcon(lienzo)