"""Boîtes de dialogue : texte, signature, propriétés de champs."""
import os
from html import escape as html_escape

from PySide6.QtCore import Qt, QPointF, QRectF, QBuffer, QIODevice, QByteArray, QSize, Signal
from PySide6.QtGui import (QColor, QFont, QFontDatabase, QImage, QPainter, QPainterPath, QPen,
                           QPixmap, QIcon)
from PySide6.QtWidgets import (QCheckBox, QColorDialog, QComboBox, QDialog, QDialogButtonBox,
                               QDoubleSpinBox, QFileDialog, QFormLayout, QHBoxLayout, QLabel,
                               QLineEdit, QListWidget, QListWidgetItem, QPlainTextEdit, QPushButton,
                               QTabWidget, QVBoxLayout, QWidget, QMessageBox, QSlider)

import pdf_core as C

APPDATA = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "EditeurPDF")
SIG_DIR = os.path.join(APPDATA, "signatures")


def qcolor_to_rgb(c: QColor):
    return (c.redF(), c.greenF(), c.blueF())


def rgb_to_qcolor(rgb):
    return QColor.fromRgbF(*[max(0.0, min(1.0, float(x))) for x in rgb[:3]])


def image_to_png(img: QImage) -> bytes:
    ba = QByteArray()
    buf = QBuffer(ba)
    buf.open(QIODevice.WriteOnly)
    img.save(buf, "PNG")
    return bytes(ba)


_ALPHA_TABLE = bytes(0 if i <= 10 else 1 for i in range(256))


def crop_alpha(img: QImage, margin=6) -> QImage:
    img = img.convertToFormat(QImage.Format_ARGB32)
    w, h = img.width(), img.height()
    bpl = img.bytesPerLine()
    data = bytes(img.constBits())
    x0, y0, x1, y1 = w, h, -1, -1
    for y in range(h):
        alpha = data[y * bpl + 3: y * bpl + 4 * w: 4]  # octet alpha (BGRA)
        alpha = alpha.translate(_ALPHA_TABLE)
        s = alpha.lstrip(b"\x00")
        if not s:
            continue
        left = w - len(s)
        right = len(alpha.rstrip(b"\x00")) - 1
        x0, x1 = min(x0, left), max(x1, right)
        y0 = min(y0, y)
        y1 = y
    if x1 < 0:
        return img
    return img.copy(max(0, x0 - margin), max(0, y0 - margin),
                    min(w, x1 + margin + 2) - max(0, x0 - margin),
                    min(h, y1 + margin + 1) - max(0, y0 - margin))


class ColorButton(QPushButton):
    changed = Signal(QColor)

    def __init__(self, color=QColor("black"), parent=None):
        super().__init__(parent)
        self.setObjectName("colorBtn")
        self.setFixedSize(34, 30)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Choisir la couleur")
        self._c = QColor(color)
        self.clicked.connect(self.pick)
        self._apply()

    def color(self):
        return QColor(self._c)

    def setColor(self, c):
        self._c = QColor(c)
        self._apply()
        self.changed.emit(self._c)

    def _apply(self):
        self.setStyleSheet(f"QPushButton#colorBtn{{background:{self._c.name()};border:2px solid #4a4f66;"
                           f"border-radius:8px;}} QPushButton#colorBtn:hover{{border-color:#8b7cff;}}")

    def pick(self):
        c = QColorDialog.getColor(self._c, self, "Couleur")
        if c.isValid():
            self.setColor(c)


def buttons(dlg, ok_text="OK"):
    bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    bb.button(QDialogButtonBox.Ok).setText(ok_text)
    bb.button(QDialogButtonBox.Ok).setObjectName("primary")
    bb.button(QDialogButtonBox.Cancel).setText("Annuler")
    bb.accepted.connect(dlg.accept)
    bb.rejected.connect(dlg.reject)
    return bb


class TextDialog(QDialog):
    """Ajout / modification d'un texte."""

    def __init__(self, parent, title, text="", family=C.FAMILIES[0], size=12, color=QColor("black"),
                 multiline=True, bold=None, italic=None, original=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumWidth(460)
        lay = QVBoxLayout(self)
        head = QLabel(title)
        head.setObjectName("dlgTitle")
        lay.addWidget(head)
        if multiline:
            self.edit = QPlainTextEdit(text)
            self.edit.setMinimumHeight(110)
        else:
            self.edit = QLineEdit(text)
        lay.addWidget(self.edit)
        form = QFormLayout()
        row = QHBoxLayout()
        self.family = QComboBox()
        if original is not None:
            self.family.addItem("Police d'origine (si possible)")
        self.family.addItems(C.FAMILIES)
        if original:
            self.family.setCurrentIndex(0)
        else:
            self.family.setCurrentText(family)
        row.addWidget(self.family, 1)
        self.size = QDoubleSpinBox()
        self.size.setRange(4, 144)
        self.size.setDecimals(1)
        self.size.setValue(size)
        self.size.setFixedWidth(90)
        row.addWidget(self.size)
        pt = QLabel("pt")
        pt.setObjectName("muted")
        row.addWidget(pt)
        self.color = ColorButton(color)
        row.addWidget(self.color)
        form.addRow("Police", row)
        self.bold = self.italic = None
        if bold is not None:
            st = QHBoxLayout()
            self.bold = QCheckBox("Gras")
            self.bold.setChecked(bold)
            self.italic = QCheckBox("Italique")
            self.italic.setChecked(bool(italic))
            st.addWidget(self.bold)
            st.addWidget(self.italic)
            st.addStretch()
            form.addRow("Style", st)
        lay.addLayout(form)
        if original is not None:
            tip = QLabel("Astuce : laissez le texte vide pour supprimer ce passage.")
            tip.setObjectName("muted")
            lay.addWidget(tip)
        lay.addWidget(buttons(self, "Appliquer"))
        self.edit.setFocus()
        if isinstance(self.edit, QLineEdit):
            self.edit.selectAll()

    def values(self):
        t = self.edit.toPlainText() if isinstance(self.edit, QPlainTextEdit) else self.edit.text()
        fam = self.family.currentText()
        use_orig = fam.startswith("Police d'origine")
        if use_orig:
            fam = None
        return dict(text=t, family=fam, use_original=use_orig, size=self.size.value(),
                    color=self.color.color(),
                    bold=self.bold.isChecked() if self.bold else False,
                    italic=self.italic.isChecked() if self.italic else False)


# ------------------------------------------------------------------ signature
class SignaturePad(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumSize(520, 200)
        self.setCursor(Qt.CrossCursor)
        self.strokes = []
        self.pen_color = QColor("#10131c")
        self.pen_width = 3.0

    def clear(self):
        self.strokes = []
        self.update()

    def mousePressEvent(self, e):
        self.strokes.append([e.position()])
        self.update()

    def mouseMoveEvent(self, e):
        if self.strokes and e.buttons() & Qt.LeftButton:
            self.strokes[-1].append(e.position())
            self.update()

    def _path(self, pts, s=1.0):
        path = QPainterPath()
        if not pts:
            return path
        P = [QPointF(p.x() * s, p.y() * s) for p in pts]
        path.moveTo(P[0])
        if len(P) == 1:
            path.lineTo(P[0] + QPointF(0.5, 0.5))
        for i in range(1, len(P) - 1):
            mid = (P[i] + P[i + 1]) / 2
            path.quadTo(P[i], mid)
        if len(P) > 1:
            path.lineTo(P[-1])
        return path

    def paint_strokes(self, p, s=1.0):
        pen = QPen(self.pen_color, self.pen_width * s, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        for st in self.strokes:
            p.drawPath(self._path(st, s))

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setBrush(QColor("#fbfbfe"))
        p.setPen(QPen(QColor("#4a4f66"), 1))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 12, 12)
        p.setPen(QPen(QColor("#c9cbe0"), 1, Qt.DashLine))
        y = self.height() * 0.72
        p.drawLine(QPointF(30, y), QPointF(self.width() - 30, y))
        if not self.strokes:
            p.setPen(QColor("#a0a3b8"))
            p.drawText(self.rect(), Qt.AlignCenter, "Signez ici avec la souris ou le stylet")
        self.paint_strokes(p)

    def image(self):
        if not self.strokes:
            return None
        s = 3.0
        img = QImage(int(self.width() * s), int(self.height() * s), QImage.Format_ARGB32)
        img.fill(Qt.transparent)
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing)
        self.paint_strokes(p, s)
        p.end()
        return crop_alpha(img, 10)


SCRIPT_FONTS = ["Segoe Script", "Lucida Handwriting", "Ink Free", "Brush Script MT", "Mistral",
                "Freestyle Script", "Vladimir Script", "Kunstler Script", "Edwardian Script ITC",
                "Gabriola", "Segoe Print", "Bradley Hand ITC", "Monotype Corsiva"]


class SignatureDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Signature")
        self.setMinimumWidth(620)
        self.result_png = None
        os.makedirs(SIG_DIR, exist_ok=True)
        lay = QVBoxLayout(self)
        t = QLabel("Créer ou choisir une signature")
        t.setObjectName("dlgTitle")
        lay.addWidget(t)
        self.tabs = QTabWidget()
        lay.addWidget(self.tabs)

        # Dessiner
        w = QWidget()
        v = QVBoxLayout(w)
        self.pad = SignaturePad()
        v.addWidget(self.pad)
        h = QHBoxLayout()
        h.addWidget(QLabel("Couleur"))
        for col in ("#10131c", "#1d3fbf", "#0b6b3a"):
            b = QPushButton()
            b.setFixedSize(26, 26)
            b.setStyleSheet(f"background:{col};border-radius:13px;border:2px solid #4a4f66;")
            b.clicked.connect(lambda _=False, c=col: self._pad_color(c))
            h.addWidget(b)
        h.addSpacing(16)
        h.addWidget(QLabel("Épaisseur"))
        sl = QSlider(Qt.Horizontal)
        sl.setRange(1, 8)
        sl.setValue(3)
        sl.setFixedWidth(120)
        sl.valueChanged.connect(lambda val: (setattr(self.pad, "pen_width", float(val)), self.pad.update()))
        h.addWidget(sl)
        h.addStretch()
        clr = QPushButton("Effacer")
        clr.clicked.connect(self.pad.clear)
        h.addWidget(clr)
        v.addLayout(h)
        self.tabs.addTab(w, "✍  Dessiner")

        # Taper
        w = QWidget()
        v = QVBoxLayout(w)
        self.name = QLineEdit()
        self.name.setPlaceholderText("Tapez votre nom…")
        v.addWidget(self.name)
        fams = set(QFontDatabase.families())
        self.font_combo = QComboBox()
        for f in SCRIPT_FONTS:
            if f in fams:
                self.font_combo.addItem(f)
        if self.font_combo.count() == 0:
            self.font_combo.addItem("Segoe UI")
        v.addWidget(self.font_combo)
        self.type_color = ColorButton(QColor("#10131c"))
        hh = QHBoxLayout()
        hh.addWidget(QLabel("Couleur"))
        hh.addWidget(self.type_color)
        hh.addStretch()
        v.addLayout(hh)
        self.preview = QLabel()
        self.preview.setMinimumHeight(140)
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setStyleSheet("background:#fbfbfe;border-radius:12px;border:1px solid #4a4f66;")
        v.addWidget(self.preview)
        self.name.textChanged.connect(self._update_preview)
        self.font_combo.currentTextChanged.connect(self._update_preview)
        self.type_color.changed.connect(self._update_preview)
        self.tabs.addTab(w, "Aa  Taper")

        # Importer
        w = QWidget()
        v = QVBoxLayout(w)
        b = QPushButton("Choisir une image (PNG, JPG)…")
        b.clicked.connect(self._import)
        v.addWidget(b)
        self.transp = QCheckBox("Rendre le fond blanc transparent")
        self.transp.setChecked(True)
        self.transp.toggled.connect(self._refresh_import)
        v.addWidget(self.transp)
        self.import_prev = QLabel("Aucune image")
        self.import_prev.setMinimumHeight(150)
        self.import_prev.setAlignment(Qt.AlignCenter)
        self.import_prev.setStyleSheet("background:#fbfbfe;color:#777;border-radius:12px;border:1px solid #4a4f66;")
        v.addWidget(self.import_prev)
        self._imported = None
        self.tabs.addTab(w, "🖼  Importer")

        # Enregistrées
        w = QWidget()
        v = QVBoxLayout(w)
        self.saved = QListWidget()
        self.saved.setViewMode(QListWidget.IconMode)
        self.saved.setIconSize(QSize(200, 80))
        self.saved.setGridSize(QSize(220, 100))
        self.saved.setResizeMode(QListWidget.Adjust)
        self.saved.setStyleSheet("QListWidget{background:#fbfbfe;border-radius:12px;} "
                                 "QListWidget::item:selected{background:#d9d4ff;border-radius:8px;}")
        self.saved.itemDoubleClicked.connect(lambda *_: self.accept())
        v.addWidget(self.saved)
        hb = QHBoxLayout()
        dl = QPushButton("Supprimer la signature sélectionnée")
        dl.clicked.connect(self._delete_saved)
        hb.addStretch()
        hb.addWidget(dl)
        v.addLayout(hb)
        self.tabs.addTab(w, "★  Enregistrées")
        self._load_saved()
        if self.saved.count():
            self.tabs.setCurrentIndex(3)

        self.keep = QCheckBox("Enregistrer cette signature pour plus tard")
        self.keep.setChecked(True)
        lay.addWidget(self.keep)
        lay.addWidget(buttons(self, "Placer la signature"))
        self._update_preview()

    def _pad_color(self, c):
        self.pad.pen_color = QColor(c)
        self.pad.update()

    def _type_image(self):
        txt = self.name.text().strip()
        if not txt:
            return None
        f = QFont(self.font_combo.currentText(), 72)
        img = QImage(1800, 300, QImage.Format_ARGB32)
        img.fill(Qt.transparent)
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        p.setFont(f)
        p.setPen(self.type_color.color())
        p.drawText(QRectF(20, 0, 1760, 300), Qt.AlignVCenter | Qt.AlignLeft, txt)
        p.end()
        return crop_alpha(img, 10)

    def _update_preview(self, *_):
        img = self._type_image()
        if img is None:
            self.preview.setPixmap(QPixmap())
            self.preview.setText("Aperçu")
            return
        self.preview.setPixmap(QPixmap.fromImage(img).scaled(540, 120, Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def _import(self):
        fn, _ = QFileDialog.getOpenFileName(self, "Image de signature", "", "Images (*.png *.jpg *.jpeg *.bmp)")
        if fn:
            self._imported = QImage(fn)
            self._refresh_import()

    def _processed_import(self):
        if self._imported is None or self._imported.isNull():
            return None
        img = self._imported.convertToFormat(QImage.Format_ARGB32)
        if img.width() > 900:
            img = img.scaledToWidth(900, Qt.SmoothTransformation)
        if self.transp.isChecked():
            for y in range(img.height()):
                for x in range(img.width()):
                    c = img.pixelColor(x, y)
                    if c.lightness() > 225:
                        c.setAlpha(0)
                        img.setPixelColor(x, y, c)
        return img

    def _refresh_import(self, *_):
        img = self._processed_import()
        if img is not None:
            self.import_prev.setPixmap(QPixmap.fromImage(img).scaled(540, 140, Qt.KeepAspectRatio,
                                                                      Qt.SmoothTransformation))

    def _load_saved(self):
        self.saved.clear()
        for fn in sorted(os.listdir(SIG_DIR), reverse=True):
            if fn.lower().endswith(".png"):
                path = os.path.join(SIG_DIR, fn)
                it = QListWidgetItem(QIcon(QPixmap(path)), "")
                it.setData(Qt.UserRole, path)
                self.saved.addItem(it)
        if self.saved.count():
            self.saved.setCurrentRow(0)

    def _delete_saved(self):
        it = self.saved.currentItem()
        if it:
            try:
                os.remove(it.data(Qt.UserRole))
            except OSError:
                pass
            self._load_saved()

    def accept(self):
        tab = self.tabs.currentIndex()
        img = None
        if tab == 0:
            img = self.pad.image()
        elif tab == 1:
            img = self._type_image()
        elif tab == 2:
            img = self._processed_import()
        else:
            it = self.saved.currentItem()
            if it:
                img = QImage(it.data(Qt.UserRole))
        if img is None or img.isNull():
            QMessageBox.information(self, "Signature", "Veuillez d'abord créer ou choisir une signature.")
            return
        self.result_png = image_to_png(img)
        self.result_size = (img.width(), img.height())
        if tab != 3 and self.keep.isChecked():
            import time
            with open(os.path.join(SIG_DIR, f"signature_{int(time.time())}.png"), "wb") as f:
                f.write(self.result_png)
        super().accept()


# ------------------------------------------------------------- champs formulaire
class FieldDialog(QDialog):
    """Création / propriétés d'un champ de formulaire."""

    def __init__(self, parent, kind, name="", value="", options=None, multiline=False, fontsize=11,
                 groups=None, editing=False):
        super().__init__(parent)
        titles = {"text": "Champ texte", "combo": "Liste déroulante", "list": "Liste de choix",
                  "radio": "Bouton radio (choix de réponse)", "check": "Case à cocher"}
        self.kind = kind
        self.setWindowTitle(titles.get(kind, "Champ"))
        self.setMinimumWidth(420)
        lay = QVBoxLayout(self)
        h = QLabel(("Propriétés — " if editing else "Nouveau — ") + titles.get(kind, "Champ"))
        h.setObjectName("dlgTitle")
        lay.addWidget(h)
        form = QFormLayout()
        lay.addLayout(form)
        self.name = QComboBox() if kind == "radio" else QLineEdit(name)
        if kind == "radio":
            self.name.setEditable(True)
            self.name.addItems(groups or [])
            self.name.setCurrentText(name)
            form.addRow("Groupe (question)", self.name)
            info = QLabel("Tous les boutons d'un même groupe s'excluent mutuellement :\n"
                          "un seul choix possible par question.")
            info.setObjectName("muted")
            lay.addWidget(info)
            if editing:
                self.name.setEnabled(False)
        else:
            form.addRow("Nom du champ", self.name)
        self.value = self.options = self.multi = None
        if kind == "text":
            self.value = QLineEdit(value)
            form.addRow("Valeur par défaut", self.value)
            self.multi = QCheckBox("Plusieurs lignes")
            self.multi.setChecked(multiline)
            form.addRow("", self.multi)
        if kind in ("combo", "list"):
            self.options = QPlainTextEdit("\n".join(options or ["Option 1", "Option 2", "Option 3"]))
            self.options.setMinimumHeight(110)
            form.addRow("Choix (un par ligne)", self.options)
        self.fontsize = None
        if kind in ("text", "combo", "list"):
            self.fontsize = QDoubleSpinBox()
            self.fontsize.setRange(0, 72)
            self.fontsize.setSpecialValueText("Automatique")
            self.fontsize.setValue(fontsize)
            form.addRow("Taille du texte", self.fontsize)
        lay.addWidget(buttons(self, "Enregistrer" if editing else "Créer"))

    def values(self):
        name = self.name.currentText() if isinstance(self.name, QComboBox) else self.name.text()
        opts = [o.strip() for o in self.options.toPlainText().splitlines() if o.strip()] if self.options else None
        return dict(name=name.strip(), value=self.value.text() if self.value else "",
                    options=opts, multiline=self.multi.isChecked() if self.multi else False,
                    fontsize=self.fontsize.value() if self.fontsize else 0)


# ------------------------------------------------------------------ bienvenue
def _store():
    import updater
    return updater.STORE


class WelcomeDialog(QDialog):
    """Message affiché une seule fois, au tout premier lancement."""

    REPO_URL = "https://github.com/DjiZoN/EditeurPDF"  # adresse fixe

    def __init__(self, parent, version_text, logo_pixmap=None):
        super().__init__(parent)
        self.setWindowTitle("Bienvenue")
        self.setFixedWidth(520)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(32, 28, 32, 24)
        lay.setSpacing(12)
        if logo_pixmap is not None:
            logo = QLabel()
            logo.setPixmap(logo_pixmap)
            logo.setAlignment(Qt.AlignCenter)
            lay.addWidget(logo)
        title = QLabel("Bienvenue dans Éditeur PDF !")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("font-size: 18pt; font-weight: 700;")
        lay.addWidget(title)
        ver = QLabel(version_text)
        ver.setAlignment(Qt.AlignCenter)
        ver.setObjectName("muted")
        lay.addWidget(ver)
        body = QLabel(
            "<p>Éditeur PDF est un <b>lecteur et éditeur de fichiers PDF gratuit et open source</b>.</p>"
            "<p>Avec lui, vous pouvez :</p>"
            "<ul style='margin-left:-20px'>"
            "<li>lire vos documents PDF&nbsp;;</li>"
            "<li>modifier le texte existant et en ajouter directement sur la page&nbsp;;</li>"
            "<li>signer vos documents&nbsp;;</li>"
            "<li>remplir et créer des formulaires (champs, cases à cocher, choix de réponse)&nbsp;;</li>"
            "<li>annoter, surligner et organiser les pages.</li>"
            "</ul>"
            "<p>Vos fichiers restent <b>sur votre ordinateur</b> : ils ne sont jamais envoyés sur Internet. "
            + ("L'application ne se connecte jamais à Internet.</p>" if _store() else
               "Seule la vérification des mises à jour consulte GitHub.</p>") +
            f"<p>Le code source est public : <a href='{self.REPO_URL}' style='color:#a99cff'>"
            "github.com/DjiZoN/EditeurPDF</a></p>")
        body.setWordWrap(True)
        body.setTextFormat(Qt.RichText)
        body.setOpenExternalLinks(True)
        body.setStyleSheet("font-size: 10.5pt; line-height: 140%;")
        lay.addWidget(body)
        tip = QLabel("Astuce : survolez un outil pour voir à quoi il sert.")
        tip.setObjectName("muted")
        tip.setAlignment(Qt.AlignCenter)
        lay.addWidget(tip)
        go = QPushButton("Commencer")
        go.setObjectName("primary")
        go.setCursor(Qt.PointingHandCursor)
        go.setMinimumHeight(38)
        go.clicked.connect(self.accept)
        lay.addWidget(go)


class WhatsNewDialog(QDialog):
    """Affichée une fois après une mise à jour : explique ce qui a changé."""

    def __init__(self, parent, version_text, changes, logo_pixmap=None):
        super().__init__(parent)
        self.setWindowTitle("Mise à jour installée")
        self.setFixedWidth(520)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(32, 28, 32, 24)
        lay.setSpacing(12)
        if logo_pixmap is not None:
            logo = QLabel()
            logo.setPixmap(logo_pixmap)
            logo.setAlignment(Qt.AlignCenter)
            lay.addWidget(logo)
        title = QLabel("Mise à jour réussie !")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("font-size: 18pt; font-weight: 700;")
        lay.addWidget(title)
        ver = QLabel(f"Vous utilisez maintenant la {version_text}")
        ver.setAlignment(Qt.AlignCenter)
        ver.setObjectName("muted")
        lay.addWidget(ver)
        html = ""
        for v, items in changes:
            if len(changes) > 1:
                html += f"<p style='margin-bottom:0'><b>Nouveautés de la {html_escape(v)}</b></p>"
            else:
                html += "<p style='margin-bottom:0'><b>Ce que fait cette mise à jour :</b></p>"
            html += "<ul style='margin-left:-20px'>" + "".join(
                f"<li style='margin-bottom:4px'>{html_escape(t)}</li>" for t in items) + "</ul>"
        body = QLabel(html)
        body.setWordWrap(True)
        body.setTextFormat(Qt.RichText)
        body.setStyleSheet("font-size: 10.5pt; line-height: 140%;")
        lay.addWidget(body)
        go = QPushButton("Continuer")
        go.setObjectName("primary")
        go.setCursor(Qt.PointingHandCursor)
        go.setMinimumHeight(38)
        go.clicked.connect(self.accept)
        lay.addWidget(go)
