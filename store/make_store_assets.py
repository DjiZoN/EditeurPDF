"""Génère les logos du paquet Microsoft Store (dans store/build/Assets)."""
import os
import sys

import qtawesome as qta
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter
from PySide6.QtWidgets import QApplication

app = QApplication([])
out = sys.argv[1]
os.makedirs(out, exist_ok=True)


def logo(w, h, name, plate=True):
    img = QImage(w, h, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    s = min(w, h)
    if plate:  # carré arrondi en dégradé, comme l'icône de l'application
        m = s * 0.06
        x0 = (w - s) / 2
        g = QLinearGradient(x0, 0, x0 + s, s)
        g.setColorAt(0, QColor("#7d6bff"))
        g.setColorAt(1, QColor("#4f8dff"))
        p.setBrush(g)
        p.setPen(Qt.NoPen)
        p.drawRoundedRect(QRectF(x0 + m, m, s - 2 * m, s - 2 * m), s * 0.2, s * 0.2)
    ic = int(s * 0.66)
    pm = qta.icon("mdi6.file-document-edit-outline", color="white").pixmap(ic, ic)
    p.drawPixmap(int((w - ic) / 2), int((h - ic) / 2), pm)
    p.end()
    img.save(os.path.join(out, name))


logo(44, 44, "Square44x44Logo.png")
logo(150, 150, "Square150x150Logo.png")
logo(310, 150, "Wide310x150Logo.png")
logo(50, 50, "StoreLogo.png")
logo(256, 256, "Square44x44Logo.targetsize-256_altform-unplated.png")
print("logos ok")
