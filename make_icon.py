"""Génère app.ico (icône de l'exécutable)."""
import qtawesome as qta
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter
from PySide6.QtWidgets import QApplication

app = QApplication([])
S = 256
img = QImage(S, S, QImage.Format_ARGB32)
img.fill(Qt.transparent)
p = QPainter(img)
p.setRenderHint(QPainter.Antialiasing)
g = QLinearGradient(0, 0, S, S)
g.setColorAt(0, QColor("#7d6bff"))
g.setColorAt(1, QColor("#4f8dff"))
p.setBrush(g)
p.setPen(Qt.NoPen)
p.drawRoundedRect(QRectF(8, 8, S - 16, S - 16), 52, 52)
pm = qta.icon("mdi6.file-document-edit-outline", color="white").pixmap(170, 170)
p.drawPixmap((S - 170) // 2, (S - 170) // 2, pm)
p.end()
img.save("app.ico")
img.save("app.png")
print("ok")
