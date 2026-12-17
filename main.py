"""Éditeur PDF — application de bureau (PySide6 + PyMuPDF)."""
import os
import sys
import traceback

import pymupdf
from PySide6.QtCore import Qt, QSettings, QSize, QTimer
from PySide6.QtGui import QAction, QColor, QIcon, QImage, QKeySequence, QPainter, QPixmap, QShortcut
from PySide6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QComboBox, QDoubleSpinBox,
                               QFileDialog, QFrame, QGridLayout, QHBoxLayout, QInputDialog, QLabel,
                               QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMessageBox,
                               QPushButton, QScrollArea, QSizePolicy, QSpinBox, QStackedWidget,
                               QTabBar, QToolButton, QVBoxLayout, QWidget)

try:
    import qtawesome as qta
except Exception:  # pragma: no cover
    qta = None

import pdf_core as C
import updater
import viewer as V
from dialogs import ColorButton, SignatureDialog, WelcomeDialog, WhatsNewDialog, qcolor_to_rgb

APP = "Éditeur PDF"
TEXT = "#e7e9f1"
MUTED = "#9aa0b4"
ACCENT = "#8b7cff"


def icon(name, color=TEXT, active="#ffffff"):
    if qta is None:
        return QIcon()
    try:
        return qta.icon(name, color=color, color_active=active, color_on=active)
    except Exception:
        return QIcon()


STYLE = """
* { font-family: 'Segoe UI'; font-size: 10pt; color: #e7e9f1; }
QMainWindow, QWidget#central { background: #16171d; }
QWidget { background: transparent; }
QFrame#header { background: #1b1c24; border-bottom: 1px solid #2a2d3a; }
QFrame#stylebar { background: #1b1c24; border-bottom: 1px solid #2a2d3a; }
QFrame#sidebar, QFrame#pagesPanel { background: #1b1c24; }
QFrame#sidebar { border-right: 1px solid #2a2d3a; }
QFrame#pagesPanel { border-left: 1px solid #2a2d3a; }
QLabel#appTitle { font-size: 13pt; font-weight: 700; }
QLabel#fileName { color: #9aa0b4; }
QLabel#section { color: #7d84a0; font-size: 8pt; font-weight: 700; letter-spacing: 1px;
                 padding: 10px 4px 4px 4px; }
QLabel#muted { color: #9aa0b4; }
QLabel#dlgTitle { font-size: 13pt; font-weight: 600; padding-bottom: 6px; }
QToolButton#tool { background: #22242f; border: 1px solid #2c2f3d; border-radius: 10px;
                   padding: 6px 8px; text-align: left; min-height: 24px; }
QToolButton#tool:hover { background: #2b2e3d; border-color: #464b63; }
QToolButton#tool:checked { background: qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 #7d6bff, stop:1 #4f8dff);
                           border: 1px solid #9a8cff; color: white; font-weight: 600; }
QToolButton#hbtn { background: #242632; border: 1px solid #2f3242; border-radius: 9px; padding: 6px 12px; }
QToolButton#hbtn:hover { background: #2f3244; border-color: #4a4f68; }
QToolButton#hbtn:pressed { background: #393d52; }
QToolButton#hbtn:disabled { color: #5c6178; background: #1f2029; border-color: #262833; }
QToolButton#primaryH { background: qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 #7d6bff, stop:1 #4f8dff);
                       border: none; border-radius: 9px; padding: 6px 14px; color: white; font-weight: 600; }
QToolButton#primaryH:hover { background: qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 #8f80ff, stop:1 #64a0ff); }
QToolButton#primaryH:disabled { background: #2a2c38; color: #6a6f86; }
QPushButton { background: #262935; border: 1px solid #343849; border-radius: 9px; padding: 7px 16px; }
QPushButton:hover { background: #30344a; border-color: #4f5570; }
QPushButton#primary, QPushButton#bigPrimary {
    background: qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 #7d6bff, stop:1 #4f8dff);
    border: none; color: white; font-weight: 600; }
QPushButton#primary:hover, QPushButton#bigPrimary:hover {
    background: qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 #8f80ff, stop:1 #64a0ff); }
QPushButton#bigPrimary, QPushButton#big { font-size: 11pt; padding: 12px 26px; border-radius: 12px; }
QPushButton#recent { text-align: left; background: #1e2029; border: 1px solid #2a2d3a; padding: 8px 12px; }
QPushButton#recent:hover { border-color: #8b7cff; }
QLineEdit, QPlainTextEdit, QComboBox, QSpinBox, QDoubleSpinBox {
    background: #12131a; border: 1px solid #343849; border-radius: 8px; padding: 5px 8px;
    selection-background-color: #7d6bff; }
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus { border-color: #8b7cff; }
QLineEdit#inlineEdit { background: #ffffff; color: #111; border: 2px solid #8b7cff; border-radius: 4px; padding: 0 4px; }
QComboBox::drop-down { border: none; width: 22px; }
QComboBox QAbstractItemView { background: #1e2029; border: 1px solid #343849; selection-background-color: #7d6bff; }
QAbstractSpinBox { padding-right: 24px; }
QAbstractSpinBox::up-button { subcontrol-origin: border; subcontrol-position: top right; width: 22px;
    border: none; border-left: 1px solid #343849; border-bottom: 1px solid #2a2d3a;
    border-top-right-radius: 8px; background: #1e2029; }
QAbstractSpinBox::down-button { subcontrol-origin: border; subcontrol-position: bottom right; width: 22px;
    border: none; border-left: 1px solid #343849; border-bottom-right-radius: 8px; background: #1e2029; }
QAbstractSpinBox::up-button:hover, QAbstractSpinBox::down-button:hover { background: #3a3560; }
QAbstractSpinBox::up-button:pressed, QAbstractSpinBox::down-button:pressed { background: #7d6bff; }
QAbstractSpinBox::up-arrow { image: url(%UP%); width: 10px; height: 10px; }
QAbstractSpinBox::down-arrow { image: url(%DOWN%); width: 10px; height: 10px; }
QAbstractSpinBox::up-arrow:disabled, QAbstractSpinBox::up-arrow:off { image: url(%UPOFF%); }
QAbstractSpinBox::down-arrow:disabled, QAbstractSpinBox::down-arrow:off { image: url(%DOWNOFF%); }
QPlainTextEdit#inlineText { background: rgba(255,255,255,240); border: 2px dashed #8b7cff; border-radius: 4px;
    padding: 0; selection-background-color: #b9b0ff; selection-color: #000; }
QCheckBox::indicator { width: 16px; height: 16px; border-radius: 4px; border: 1px solid #4a4f66; background: #12131a; }
QCheckBox::indicator:checked { background: #8b7cff; border-color: #8b7cff; }
QScrollBar:vertical { background: transparent; width: 11px; margin: 2px; }
QScrollBar::handle:vertical { background: #3a3e52; border-radius: 4px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: #50567a; }
QScrollBar:horizontal { background: transparent; height: 11px; margin: 2px; }
QScrollBar::handle:horizontal { background: #3a3e52; border-radius: 4px; min-width: 30px; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
QListWidget#thumbs { background: transparent; border: none; outline: none; }
QListWidget#thumbs::item { color: #9aa0b4; border-radius: 8px; padding: 6px; margin: 2px; }
QListWidget#thumbs::item:selected { background: #2c2a4a; color: white; border: 1px solid #8b7cff; }
QListWidget#thumbs::item:hover { background: #23253a; }
QTabWidget::pane { border: 1px solid #2c2f3d; border-radius: 10px; top: -1px; background: #1b1c24; padding: 8px; }
QTabBar::tab { background: #22242f; border: 1px solid #2c2f3d; padding: 7px 16px; margin-right: 4px;
               border-top-left-radius: 9px; border-top-right-radius: 9px; }
QTabBar::tab:selected { background: #2c2a4a; border-color: #8b7cff; }
QDialog, QMessageBox, QInputDialog { background: #1b1c24; }
QMenu { background: #1e2029; border: 1px solid #343849; border-radius: 8px; padding: 4px; }
QMenu::item { padding: 6px 22px; border-radius: 6px; }
QMenu::item:selected { background: #7d6bff; }
QMenu::separator { height: 1px; background: #343849; margin: 4px 8px; }
QToolTip { background: #262935; color: #e7e9f1; border: 1px solid #4a4f66; padding: 5px; border-radius: 6px; }
QStatusBar { background: #1b1c24; border-top: 1px solid #2a2d3a; color: #9aa0b4; }
QLabel#toast { background: #2c2a4a; border: 1px solid #8b7cff; border-radius: 8px; padding: 2px 10px; color: white; }
QFrame#vsep { background: #2f3242; max-width: 1px; min-width: 1px; }
QSlider::groove:horizontal { height: 4px; background: #343849; border-radius: 2px; }
QSlider::sub-page:horizontal { background: #8b7cff; border-radius: 2px; }
QSlider::handle:horizontal { background: white; width: 14px; height: 14px; margin: -5px 0; border-radius: 7px; }
QFrame#card { background: #1b1c24; border: 1px solid #2a2d3a; border-radius: 18px; }
"""

TOOLS = [
    ("NAVIGATION", [
        (V.SELECT, "Sélection", "mdi6.cursor-default-outline", "V",
         "Sélectionner, déplacer (glisser), redimensionner (poignée), double-clic = modifier, Suppr = effacer, Alt+clic = objet en dessous"),
        (V.FILL, "Remplir", "mdi6.gesture-tap", "F", "Cliquez sur un champ du formulaire pour le remplir"),
    ]),
    ("TEXTE", [
        (V.EDIT_TEXT, "Modifier texte", "mdi6.text-box-edit-outline", "E",
         "Survolez puis cliquez sur un texte existant du PDF pour le modifier ou le supprimer"),
        (V.ADD_TEXT, "Ajouter texte", "mdi6.format-text", "T", "Cliquez où vous voulez écrire, puis tapez directement sur la page (Ctrl+Entrée ou clic ailleurs pour valider)"),
        (V.DATE, "Date du jour", "mdi6.calendar-today", "D", "Cliquez pour insérer la date d'aujourd'hui"),
    ]),
    ("SIGNER", [
        (V.SIGN, "Signature", "mdi6.draw-pen", "S",
         "Créez votre signature, puis cliquez (ou glissez pour la taille) pour la placer"),
        (V.IMAGE, "Image", "mdi6.image-plus", "I", "Choisissez une image puis cliquez pour la placer"),
        (V.CHECK, "Crochet ✓", "mdi6.check-bold", "K", "Cliquez pour ajouter un crochet"),
        (V.CROSS, "Croix ✗", "mdi6.close-thick", "X", "Cliquez pour ajouter une croix"),
    ]),
    ("FORMULAIRE", [
        (V.F_TEXT, "Champ texte", "mdi6.form-textbox", None,
         "Cliquez ou glissez pour créer une zone de saisie"),
        (V.F_CHECK, "Case à cocher", "mdi6.checkbox-marked-outline", None, "Cliquez pour ajouter une case à cocher"),
        (V.F_RADIO, "Choix unique", "mdi6.radiobox-marked", None,
         "Boutons radio : chaque clic ajoute un choix de réponse au groupe (question) indiqué"),
        (V.F_COMBO, "Liste déroul.", "mdi6.form-dropdown", None, "Glissez pour créer une liste déroulante"),
        (V.F_LIST, "Liste choix", "mdi6.format-list-bulleted-square", None, "Glissez pour créer une liste de choix"),
    ]),
    ("ANNOTER", [
        (V.HIGHLIGHT, "Surligner", "mdi6.marker", "H", "Glissez sur le texte à surligner"),
        (V.UNDERLINE, "Souligner", "mdi6.format-underline", "U", "Glissez sur le texte à souligner"),
        (V.STRIKE, "Barrer", "mdi6.format-strikethrough", None, "Glissez sur le texte à barrer"),
        (V.NOTE, "Note", "mdi6.comment-text-outline", "N", "Cliquez pour ajouter une note (commentaire)"),
        (V.PEN, "Crayon", "mdi6.pencil", "P", "Dessinez à main levée"),
    ]),
    ("FORMES", [
        (V.RECT, "Rectangle", "mdi6.square-outline", "R", "Glissez pour dessiner un rectangle"),
        (V.ELLIPSE, "Ellipse", "mdi6.circle-outline", "O", "Glissez pour dessiner une ellipse"),
        (V.LINE, "Ligne", "mdi6.vector-line", "L", "Glissez pour tracer une ligne"),
        (V.ARROW, "Flèche", "mdi6.arrow-top-right", "A", "Glissez pour tracer une flèche"),
    ]),
    ("MASQUER", [
        (V.WHITEOUT, "Effacer zone", "mdi6.eraser", "W",
         "Glissez sur une zone : son contenu est supprimé définitivement (fond blanc)"),
        (V.REDACT, "Caviarder", "mdi6.eye-off-outline", None,
         "Glissez sur une zone : contenu supprimé et remplacé par un bloc noir"),
    ]),
]

def build_style():
    """Génère les images des flèches des sélecteurs puis retourne la feuille de style."""
    d = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "EditeurPDF", "ui")
    os.makedirs(d, exist_ok=True)
    rep = {}
    for key, name, col in (("%UP%", "mdi6.chevron-up", TEXT), ("%DOWN%", "mdi6.chevron-down", TEXT),
                           ("%UPOFF%", "mdi6.chevron-up", "#565b72"), ("%DOWNOFF%", "mdi6.chevron-down", "#565b72")):
        path = os.path.join(d, key.strip("%").lower() + ".png")
        if qta is not None:
            try:
                qta.icon(name, color=col).pixmap(32, 32).save(path)
            except Exception:
                pass
        rep[key] = path.replace("\\", "/")
    st = STYLE
    for k, v in rep.items():
        st = st.replace(k, v)
    return st


MONTHS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre",
          "octobre", "novembre", "décembre"]


PDF_DROP_EXT = (".pdf", ".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff")


class PagesList(QListWidget):
    """Aperçu des pages : on peut y glisser des PDF pour ajouter leurs pages au document."""

    def __init__(self, win, **kw):
        super().__init__(**kw)
        self.win = win
        self.drop_row = None  # position d'insertion pendant le glisser (0..count)
        self.setAcceptDrops(True)
        self.viewport().setAcceptDrops(True)

    def _files(self, e):
        if not e.mimeData().hasUrls():
            return []
        return [u.toLocalFile() for u in e.mimeData().urls()
                if u.isLocalFile() and u.toLocalFile().lower().endswith(PDF_DROP_EXT)
                and os.path.isfile(u.toLocalFile())]

    def _row_at(self, pos):
        it = self.itemAt(pos)
        if it is None:
            return self.count()
        r = self.visualItemRect(it)
        row = self.row(it)
        return row + 1 if pos.y() > r.center().y() else row

    def dragEnterEvent(self, e):
        if self._files(e):
            e.acceptProposedAction()
        else:
            e.ignore()

    def dragMoveEvent(self, e):
        if not self._files(e):
            e.ignore()
            return
        e.acceptProposedAction()
        row = self._row_at(e.position().toPoint()) if self.win.doc else None
        if row != self.drop_row:
            self.drop_row = row
            self.viewport().update()

    def dragLeaveEvent(self, e):
        self.drop_row = None
        self.viewport().update()

    def dropEvent(self, e):
        files = self._files(e)
        row, self.drop_row = self.drop_row, None
        self.viewport().update()
        if not files:
            e.ignore()
            return
        e.acceptProposedAction()
        if self.win.doc is None:  # aucun document : on ouvre simplement les fichiers
            for fn in files:
                self.win.open_path(fn)
            return
        self.win.insert_files(files, self.count() if row is None else row)

    def paintEvent(self, e):
        super().paintEvent(e)
        if self.drop_row is None:
            return
        if self.count() == 0:
            y = 4
        elif self.drop_row < self.count():
            y = self.visualItemRect(self.item(self.drop_row)).top() - 3
        else:
            y = self.visualItemRect(self.item(self.count() - 1)).bottom() + 3
        p = QPainter(self.viewport())
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(ACCENT))
        p.drawRoundedRect(6, y - 2, self.viewport().width() - 12, 4, 2, 2)
        p.drawEllipse(2, y - 5, 10, 10)
        p.end()


DOC_TABS_STYLE = """
QTabBar#docTabs { background: #16171e; }
QTabBar#docTabs::tab { background: #1c1d26; color: #9aa0b4; border: none; border-right: 1px solid #262935;
    border-top: 2px solid transparent; padding: 7px 10px 7px 14px; min-width: 90px; max-width: 240px; }
QTabBar#docTabs::tab:hover { background: #23252f; color: #d8dbe6; }
QTabBar#docTabs::tab:selected { background: #22242f; color: #ffffff; border-top: 2px solid #8b7cff; }
QTabBar#docTabs::close-button { subcontrol-position: right; }
"""


class DocTab:
    """Un document ouvert dans un onglet : son PDF, sa vue et son historique."""

    def __init__(self, win, doc, path):
        self.doc = doc
        self.path = path
        self.dirty = False
        self.undo_stack, self.redo_stack = [], []
        self.view = V.PdfView(win)
        self.view.pageChanged.connect(lambda i: win._page_changed(i) if win.cur is self else None)

    def title(self):
        return os.path.basename(self.path) if self.path else "Sans titre.pdf"


class MainWindow(QMainWindow):
    # Le document actif : ces attributs renvoient à l'onglet courant.
    def _tab_attr(name, default=None):
        def get(self):
            return getattr(self.cur, name) if self.cur else default

        def set_(self, value):
            if self.cur:
                setattr(self.cur, name, value)
        return property(get, set_)

    doc = _tab_attr("doc")
    path = _tab_attr("path")
    dirty = _tab_attr("dirty", False)
    undo_stack = property(lambda self: self.cur.undo_stack if self.cur else [])
    redo_stack = property(lambda self: self.cur.redo_stack if self.cur else [])
    view = property(lambda self: self.cur.view if self.cur else self.idle_view)
    del _tab_attr

    def __init__(self):
        super().__init__()
        self.settings = QSettings("EditeurPDF", "EditeurPDF")
        self.tabs = []
        self.cur = None
        self.tool_key = V.SELECT
        self.thumb_queue = []
        self.setWindowTitle(APP)
        self.resize(1440, 900)
        self.setAcceptDrops(True)

        central = QWidget(objectName="central")
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_header())
        root.addWidget(self._build_stylebar())
        body = QHBoxLayout()
        body.setSpacing(0)
        root.addLayout(body, 1)
        body.addWidget(self._build_sidebar())
        center = QVBoxLayout()
        center.setSpacing(0)
        center.addWidget(self._build_tabbar())
        self.stack = QStackedWidget()
        self.idle_view = V.PdfView(self)  # vue vide utilisée quand aucun document n'est ouvert
        self.welcome_page = self._build_welcome()
        self.stack.addWidget(self.welcome_page)
        center.addWidget(self.stack, 1)
        body.addLayout(center, 1)
        body.addWidget(self._build_pages_panel())

        sb = self.statusBar()
        self.hint = QLabel("")
        sb.addWidget(self.hint, 1)
        self.toast_lbl = QLabel(objectName="toast")
        self.toast_lbl.hide()
        sb.addPermanentWidget(self.toast_lbl)
        self.toast_timer = QTimer(self, singleShot=True, timeout=self.toast_lbl.hide)
        self.thumb_timer = QTimer(self, interval=15, timeout=self._thumb_step)

        self._shortcuts()
        for sig in (self.family.currentTextChanged, self.fsize.valueChanged, self.color_btn.changed):
            sig.connect(lambda *_: self.view.update_inline_style())
        self.select_tool(V.SELECT)
        self._update_enabled()
        self.update_state = None
        if updater.STORE:
            # Installée par le Microsoft Store : les mises à jour viennent du Store, aucune connexion.
            self.update_state = "store"
            self._set_version_ui(f"{self._cur()} · Microsoft Store", "muted", "mdi6.microsoft-windows",
                                 "#7d84a0", "Les mises à jour sont installées automatiquement par le "
                                 "Microsoft Store.")
        else:
            updater.cleanup_previous()
            QTimer.singleShot(6000, updater.cleanup_previous)  # l'ancienne version peut encore se fermer
            QTimer.singleShot(800, self.check_updates)
        if not self.settings.value("welcome_done", False, type=bool):
            self.settings.setValue("last_version", updater.VERSION)
            QTimer.singleShot(350, self.show_welcome)
        elif self.settings.value("last_version", "") != updater.VERSION:
            QTimer.singleShot(350, self.show_whats_new)

    def show_welcome(self):
        """Message de bienvenue : une seule fois, au tout premier lancement."""
        self.settings.setValue("welcome_done", True)  # enregistré avant : ne réapparaît jamais
        self.settings.sync()
        ver = "Version " + updater.fmt(updater.parse_version(updater.VERSION))
        WelcomeDialog(self, ver, icon("mdi6.file-pdf-box", ACCENT).pixmap(64, 64)).exec()

    def show_whats_new(self):
        """Après une mise à jour (premier lancement d'une nouvelle version) : ce qui a changé."""
        previous = self.settings.value("last_version", "") or None
        self.settings.setValue("last_version", updater.VERSION)  # une seule fois par version
        self.settings.sync()
        if previous and updater.parse_version(previous) and \
                updater.parse_version(previous) > updater.parse_version(updater.VERSION):
            return  # retour à une version plus ancienne : rien à annoncer
        changes = updater.changes_since(previous)
        if changes:
            WhatsNewDialog(self, self._cur(), changes, icon("mdi6.party-popper", ACCENT).pixmap(64, 64)).exec()

    # ------------------------------------------------------------ construction UI
    def _hbtn(self, text, ic, slot, tip="", primary=False):
        b = QToolButton(objectName="primaryH" if primary else "hbtn")
        b.setText(text)
        b.setIcon(icon(ic, "#ffffff" if primary else TEXT))
        b.setIconSize(QSize(18, 18))
        b.setToolButtonStyle(Qt.ToolButtonTextBesideIcon if text else Qt.ToolButtonIconOnly)
        b.setToolTip(tip or text)
        b.setCursor(Qt.PointingHandCursor)
        b.clicked.connect(slot)
        return b

    def _sep(self):
        f = QFrame(objectName="vsep")
        f.setFixedHeight(26)
        return f

    def _build_header(self):
        h = QFrame(objectName="header")
        lay = QHBoxLayout(h)
        lay.setContentsMargins(14, 8, 14, 8)
        lay.setSpacing(6)
        logo = QLabel()
        logo.setPixmap(icon("mdi6.file-pdf-box", ACCENT).pixmap(30, 30))
        lay.addWidget(logo)
        t = QLabel(APP, objectName="appTitle")
        lay.addWidget(t)
        self.file_lbl = QLabel("", objectName="fileName")
        lay.addWidget(self.file_lbl)
        lay.addSpacing(14)
        lay.addWidget(self._hbtn("Ouvrir", "mdi6.folder-open-outline", self.open_dialog, "Ouvrir un PDF (Ctrl+O)"))
        self.b_save = self._hbtn("Enregistrer", "mdi6.content-save-outline", self.save, "Enregistrer (Ctrl+S)", True)
        lay.addWidget(self.b_save)
        self.b_saveas = self._hbtn("", "mdi6.content-save-edit-outline", self.save_as,
                                   "Enregistrer sous… (Ctrl+Maj+S)")
        lay.addWidget(self.b_saveas)
        self.b_flat = self._hbtn("", "mdi6.layers-outline", self.export_flat,
                                 "Exporter une copie aplatie (annotations, signatures et champs fusionnés)")
        lay.addWidget(self.b_flat)
        self.b_print = self._hbtn("", "mdi6.printer-outline", self.print_doc, "Imprimer (Ctrl+P)")
        lay.addWidget(self.b_print)
        lay.addWidget(self._sep())
        self.b_undo = self._hbtn("", "mdi6.undo", self.undo, "Annuler (Ctrl+Z)")
        self.b_redo = self._hbtn("", "mdi6.redo", self.redo, "Rétablir (Ctrl+Y)")
        lay.addWidget(self.b_undo)
        lay.addWidget(self.b_redo)
        self.b_del = self._hbtn("", "mdi6.delete-outline", lambda: self.view.delete_selection(),
                                "Supprimer l'élément sélectionné (Suppr)")
        lay.addWidget(self.b_del)
        lay.addStretch()
        self.b_zout = self._hbtn("", "mdi6.magnify-minus-outline", lambda: self.view.set_zoom(self.view.zoom / 1.2),
                                 "Zoom arrière (Ctrl+-)")
        lay.addWidget(self.b_zout)
        self.zoom_lbl = QLabel("125 %")
        self.zoom_lbl.setFixedWidth(52)
        self.zoom_lbl.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.zoom_lbl)
        self.b_zin = self._hbtn("", "mdi6.magnify-plus-outline", lambda: self.view.set_zoom(self.view.zoom * 1.2),
                                "Zoom avant (Ctrl++)")
        lay.addWidget(self.b_zin)
        self.b_fit = self._hbtn("", "mdi6.arrow-expand-horizontal", lambda: self.view.fit_width(),
                                "Ajuster à la largeur")
        lay.addWidget(self.b_fit)
        lay.addWidget(self._sep())
        lay.addWidget(QLabel("Page"))
        self.page_spin = QSpinBox()
        self.page_spin.setMinimum(1)
        self.page_spin.setFixedWidth(78)
        self.page_spin.editingFinished.connect(lambda: self.view.go_to_page(self.page_spin.value() - 1))
        lay.addWidget(self.page_spin)
        self.page_total = QLabel("/ 0")
        lay.addWidget(self.page_total)
        return h

    def _build_stylebar(self):
        f = QFrame(objectName="stylebar")
        lay = QHBoxLayout(f)
        lay.setContentsMargins(14, 6, 14, 6)
        lay.setSpacing(8)
        pal = QLabel()
        pal.setPixmap(icon("mdi6.palette", MUTED).pixmap(18, 18))
        lay.addWidget(pal)
        lay.addWidget(QLabel("Police"))
        self.family = QComboBox()
        self.family.addItems(C.FAMILIES)
        lay.addWidget(self.family)
        self.fsize = QDoubleSpinBox()
        self.fsize.setRange(4, 144)
        self.fsize.setValue(12)
        self.fsize.setDecimals(1)
        self.fsize.setFixedWidth(86)
        lay.addWidget(self.fsize)
        lay.addWidget(QLabel("pt", objectName="muted"))
        lay.addWidget(self._sep())
        lay.addWidget(QLabel("Couleur"))
        self.color_btn = ColorButton(QColor("#111111"))
        lay.addWidget(self.color_btn)
        for col in ("#111111", "#1d4ed8", "#dc2626", "#16a34a", "#9333ea"):
            b = QPushButton()
            b.setFixedSize(20, 20)
            b.setCursor(Qt.PointingHandCursor)
            b.setToolTip(col)
            b.setStyleSheet(f"QPushButton{{background:{col};border-radius:10px;border:2px solid #3a3e52;padding:0;}}"
                            f"QPushButton:hover{{border-color:#ffffff;}}")
            b.clicked.connect(lambda _=False, c=col: self.color_btn.setColor(QColor(c)))
            lay.addWidget(b)
        lay.addWidget(self._sep())
        lay.addWidget(QLabel("Épaisseur"))
        self.width_spin = QDoubleSpinBox()
        self.width_spin.setRange(0.5, 20)
        self.width_spin.setSingleStep(0.5)
        self.width_spin.setValue(2)
        self.width_spin.setDecimals(1)
        self.width_spin.setFixedWidth(78)
        lay.addWidget(self.width_spin)
        lay.addWidget(QLabel("pt", objectName="muted"))
        self.fill_chk = QCheckBox("Remplir")
        lay.addWidget(self.fill_chk)
        self.fill_btn = ColorButton(QColor("#cfe0ff"))
        lay.addWidget(self.fill_btn)
        lay.addWidget(self._sep())
        lay.addWidget(QLabel("Surligneur"))
        self.hl_btn = ColorButton(QColor("#ffe14d"))
        lay.addWidget(self.hl_btn)
        lay.addWidget(self._sep())
        lay.addWidget(QLabel("Date"))
        self.date_fmt = QComboBox()
        self.date_fmt.addItems(["AAAA-MM-JJ", "JJ/MM/AAAA", "JJ mois AAAA"])
        lay.addWidget(self.date_fmt)
        lay.addStretch()
        self.version_btn = QToolButton(objectName="versionBtn")
        self.version_btn.setCursor(Qt.PointingHandCursor)
        self.version_btn.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.version_btn.setIconSize(QSize(16, 16))
        self.version_btn.clicked.connect(self._version_clicked)
        lay.addWidget(self.version_btn)
        return f

    def _build_sidebar(self):
        f = QFrame(objectName="sidebar")
        f.setFixedWidth(292)
        outer = QVBoxLayout(f)
        outer.setContentsMargins(0, 0, 0, 0)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setFrameShape(QFrame.NoFrame)
        sc.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        outer.addWidget(sc)
        inner = QWidget()
        sc.setWidget(inner)
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(12, 4, 12, 12)
        lay.setSpacing(4)
        self.tool_group = QButtonGroup(self)
        self.tool_group.setExclusive(True)
        self.tool_buttons = {}
        self.tool_hints = {}
        for section, tools in TOOLS:
            lay.addWidget(QLabel(section, objectName="section"))
            grid = QGridLayout()
            grid.setSpacing(6)
            for n, (key, label, ic, sc_key, hint) in enumerate(tools):
                b = QToolButton(objectName="tool")
                b.setText(label)
                b.setIcon(icon(ic))
                b.setIconSize(QSize(19, 19))
                b.setCheckable(True)
                b.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
                b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
                b.setCursor(Qt.PointingHandCursor)
                b.setToolTip(f"<b>{label}</b>" + (f" &nbsp;<span style='color:#9aa0b4'>({sc_key})</span>" if sc_key else "")
                             + f"<br>{hint}")
                b.clicked.connect(lambda _=False, k=key: self.select_tool(k))
                self.tool_group.addButton(b)
                self.tool_buttons[key] = b
                self.tool_hints[key] = hint
                grid.addWidget(b, n // 2, n % 2)
                if sc_key:
                    QShortcut(QKeySequence(sc_key), self, activated=lambda k=key: self._tool_shortcut(k))
            lay.addLayout(grid)
        lay.addStretch()
        return f

    def _build_pages_panel(self):
        f = QFrame(objectName="pagesPanel")
        f.setFixedWidth(200)
        lay = QVBoxLayout(f)
        lay.setContentsMargins(10, 4, 10, 10)
        lay.setSpacing(6)
        lay.addWidget(QLabel("PAGES", objectName="section"))
        self.thumbs = PagesList(self, objectName="thumbs")
        self.thumbs.setToolTip("Glissez un PDF ici pour ajouter ses pages à ce document")
        self.thumbs.setViewMode(QListWidget.IconMode)
        self.thumbs.setFlow(QListWidget.TopToBottom)
        self.thumbs.setWrapping(False)
        self.thumbs.setMovement(QListWidget.Static)  # (désactive les dépôts : on les réactive ci-dessous)
        self.thumbs.setAcceptDrops(True)
        self.thumbs.viewport().setAcceptDrops(True)
        self.thumbs.setIconSize(QSize(130, 170))
        # Case fixe : miniature (130×170 max) + numéro dessous, quelle que soit la taille de la page
        self.thumbs.setGridSize(QSize(150, 206))
        self.thumbs.setUniformItemSizes(True)
        self.thumbs.setResizeMode(QListWidget.Adjust)
        self.thumbs.currentRowChanged.connect(self._thumb_clicked)
        lay.addWidget(self.thumbs, 1)
        grid = QGridLayout()
        grid.setSpacing(5)
        self.page_btns = [
            self._hbtn("", "mdi6.rotate-left", lambda: self.rotate_page(-90), "Pivoter la page à gauche"),
            self._hbtn("", "mdi6.rotate-right", lambda: self.rotate_page(90), "Pivoter la page à droite"),
            self._hbtn("", "mdi6.arrow-up", lambda: self.move_page(-1), "Monter la page"),
            self._hbtn("", "mdi6.arrow-down", lambda: self.move_page(1), "Descendre la page"),
            self._hbtn("", "mdi6.file-plus-outline", self.insert_blank, "Insérer une page blanche après"),
            self._hbtn("", "mdi6.file-document-multiple-outline", self.merge_pdf,
                       "Insérer les pages d'un autre PDF après la page courante"),
            self._hbtn("", "mdi6.content-copy", self.duplicate_page, "Dupliquer la page"),
            self._hbtn("", "mdi6.delete-outline", self.delete_page, "Supprimer la page"),
        ]
        for n, b in enumerate(self.page_btns):
            grid.addWidget(b, n // 4, n % 4)
        lay.addLayout(grid)
        return f

    def _build_tabbar(self):
        self.tab_row = QFrame(objectName="tabRow")
        self.tab_row.setStyleSheet("QFrame#tabRow { background: #16171e; border-bottom: 1px solid #262935; }"
                                   + DOC_TABS_STYLE)
        lay = QHBoxLayout(self.tab_row)
        lay.setContentsMargins(0, 0, 6, 0)
        lay.setSpacing(4)
        self.tabbar = QTabBar(objectName="docTabs")
        self.tabbar.setTabsClosable(True)
        self.tabbar.setMovable(True)
        self.tabbar.setExpanding(False)
        self.tabbar.setDocumentMode(True)
        self.tabbar.setElideMode(Qt.ElideMiddle)
        self.tabbar.setUsesScrollButtons(True)
        self.tabbar.currentChanged.connect(self._tab_changed)
        self.tabbar.tabCloseRequested.connect(lambda i: self.close_tab(self._tab_at(i)))
        self.tabbar.tabMoved.connect(self._tab_moved)
        lay.addWidget(self.tabbar)
        plus = QToolButton(objectName="hbtn")
        plus.setIcon(icon("mdi6.plus"))
        plus.setToolTip("Ouvrir un autre PDF dans un nouvel onglet (Ctrl+O)")
        plus.setCursor(Qt.PointingHandCursor)
        plus.clicked.connect(self.open_dialog)
        lay.addWidget(plus)
        lay.addStretch()
        self.tab_row.hide()
        return self.tab_row

    def _tab_at(self, i):
        return self.tabbar.tabData(i)

    def _tab_index(self, tab):
        for i in range(self.tabbar.count()):
            if self.tabbar.tabData(i) is tab:
                return i
        return -1

    def _tab_moved(self, *_):
        self.tabs = [self.tabbar.tabData(i) for i in range(self.tabbar.count())]

    def _tab_changed(self, i):
        tab = self._tab_at(i) if i >= 0 else None
        if tab is self.cur:
            return
        if self.cur:
            self.cur.view.close_inline(True)
        self.cur = tab
        if tab:
            self.stack.setCurrentWidget(tab.view)
            tab.view.set_tool(self.tool_key)
            self.rebuild_thumbs()
            self.page_total.setText(f"/ {len(tab.doc)}")
            self.page_spin.setMaximum(len(tab.doc))
            self._page_changed(self.cur_page())
            self.zoom_changed(tab.view.zoom)
        else:
            self.rebuild_thumbs()
            self.page_total.setText("/ 0")
            self._refresh_recent()
        self._update_enabled()
        self.selection_changed(self.view.sel)

    def add_tab(self, doc, path):
        tab = DocTab(self, doc, path)
        self.tabs.append(tab)
        self.stack.addWidget(tab.view)
        self.tabbar.blockSignals(True)  # addTab émet currentChanged avant que l'onglet ait ses données
        i = self.tabbar.addTab(icon("mdi6.file-pdf-box", MUTED), tab.title())
        self.tabbar.setTabData(i, tab)
        close = QToolButton(objectName="tabClose")
        close.setIcon(icon("mdi6.close", MUTED))
        close.setIconSize(QSize(14, 14))
        close.setFixedSize(20, 20)
        close.setCursor(Qt.PointingHandCursor)
        close.setToolTip("Fermer l'onglet (Ctrl+W)")
        close.setStyleSheet("QToolButton#tabClose{background:transparent;border:none;border-radius:4px;}"
                            "QToolButton#tabClose:hover{background:#3a1520;}")
        close.clicked.connect(lambda _=False, t=tab: self.close_tab(t))
        self.tabbar.setTabButton(i, QTabBar.RightSide, close)
        self.tabbar.setCurrentIndex(i)
        self.tabbar.blockSignals(False)
        self.tab_row.show()
        self._tab_changed(i)
        return tab

    def find_tab(self, path):
        norm = os.path.normcase(os.path.abspath(path))
        for t in self.tabs:
            if t.path and os.path.normcase(os.path.abspath(t.path)) == norm:
                return t
        return None

    def activate(self, tab):
        i = self._tab_index(tab)
        if i >= 0:
            self.tabbar.setCurrentIndex(i)

    def close_tab(self, tab=None):
        tab = tab or self.cur
        if tab is None:
            return True
        self.activate(tab)
        if not self.confirm_discard():
            return False
        tab.view.close_inline(False)
        i = self._tab_index(tab)
        self.tabs.remove(tab)
        self.stack.removeWidget(tab.view)
        self.tabbar.removeTab(i)  # -> _tab_changed vers l'onglet voisin
        tab.view.deleteLater()
        if not self.tabs:
            self.cur = None
            self.tab_row.hide()
            self._tab_changed(-1)
            self.stack.setCurrentWidget(self.welcome_page)
        return True

    def cycle_tab(self, step):
        n = self.tabbar.count()
        if n > 1:
            self.tabbar.setCurrentIndex((self.tabbar.currentIndex() + step) % n)

    def _build_welcome(self):
        w = QWidget()
        outer = QVBoxLayout(w)
        outer.addStretch()
        row = QHBoxLayout()
        row.addStretch()
        card = QFrame(objectName="card")
        card.setFixedWidth(560)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(40, 36, 40, 36)
        lay.setSpacing(12)
        ic = QLabel()
        ic.setPixmap(icon("mdi6.file-pdf-box", ACCENT).pixmap(84, 84))
        ic.setAlignment(Qt.AlignCenter)
        lay.addWidget(ic)
        t = QLabel("Éditeur PDF")
        t.setAlignment(Qt.AlignCenter)
        t.setStyleSheet("font-size: 22pt; font-weight: 700;")
        lay.addWidget(t)
        s = QLabel("Modifiez le texte, signez, remplissez et créez des formulaires —\n"
                   "tout se passe sur votre ordinateur.")
        s.setAlignment(Qt.AlignCenter)
        s.setObjectName("muted")
        lay.addWidget(s)
        lay.addSpacing(10)
        b = QPushButton(icon("mdi6.folder-open-outline", "white"), "  Ouvrir un PDF", objectName="bigPrimary")
        b.setCursor(Qt.PointingHandCursor)
        b.clicked.connect(self.open_dialog)
        lay.addWidget(b)
        b2 = QPushButton(icon("mdi6.file-outline"), "  Nouveau document vierge", objectName="big")
        b2.setCursor(Qt.PointingHandCursor)
        b2.clicked.connect(self.new_doc)
        lay.addWidget(b2)
        hint = QLabel("…ou glissez-déposez un fichier PDF dans cette fenêtre")
        hint.setAlignment(Qt.AlignCenter)
        hint.setObjectName("muted")
        lay.addWidget(hint)
        self.recent_box = QVBoxLayout()
        self.recent_box.setSpacing(6)
        lay.addLayout(self.recent_box)
        row.addWidget(card)
        row.addStretch()
        outer.addLayout(row)
        outer.addStretch()
        self._refresh_recent()
        return w

    def _refresh_recent(self):
        while self.recent_box.count():
            it = self.recent_box.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        rec = [p for p in (self.settings.value("recent", []) or []) if os.path.exists(p)][:5]
        if rec:
            lbl = QLabel("RÉCENTS", objectName="section")
            self.recent_box.addWidget(lbl)
        for p in rec:
            b = QPushButton(icon("mdi6.file-pdf-box", MUTED), "  " + os.path.basename(p), objectName="recent")
            b.setToolTip(p)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, p=p: self.open_path(p))
            self.recent_box.addWidget(b)

    def _shortcuts(self):
        for seq, fn in ((QKeySequence.Open, self.open_dialog), (QKeySequence.Save, self.save),
                        ("Ctrl+Shift+S", self.save_as), (QKeySequence.Undo, self.undo),
                        ("Ctrl+Y", self.redo), ("Ctrl+Shift+Z", self.redo), (QKeySequence.Print, self.print_doc),
                        ("Ctrl++", lambda: self.view.set_zoom(self.view.zoom * 1.2)),
                        ("Ctrl+=", lambda: self.view.set_zoom(self.view.zoom * 1.2)),
                        ("Ctrl+-", lambda: self.view.set_zoom(self.view.zoom / 1.2)),
                        ("Ctrl+0", lambda: self.view.fit_width()), ("Ctrl+N", self.new_doc),
                        ("Ctrl+W", self.close_tab), ("Ctrl+F4", self.close_tab),
                        ("Ctrl+Tab", lambda: self.cycle_tab(1)), ("Ctrl+PgDown", lambda: self.cycle_tab(1)),
                        ("Ctrl+Shift+Tab", lambda: self.cycle_tab(-1)), ("Ctrl+PgUp", lambda: self.cycle_tab(-1))):
            QShortcut(QKeySequence(seq), self, activated=fn)

    def _tool_shortcut(self, key):
        fw = QApplication.focusWidget()
        if fw and (fw.inherits("QLineEdit") or fw.inherits("QPlainTextEdit") or fw.inherits("QAbstractSpinBox")):
            return
        if self.doc:
            self.select_tool(key)

    # ------------------------------------------------------------ état / style
    def current_qcolor(self):
        return self.color_btn.color()

    def current_color(self):
        return qcolor_to_rgb(self.color_btn.color())

    def font_size(self):
        return self.fsize.value()

    def set_style_values(self, family, size, qcolor):
        for wdg in (self.family, self.fsize, self.color_btn):
            wdg.blockSignals(True)
        self.family.setCurrentText(family)
        self.fsize.setValue(size)
        self.color_btn.setColor(qcolor)
        for wdg in (self.family, self.fsize, self.color_btn):
            wdg.blockSignals(False)

    def font_family(self):
        return self.family.currentText()

    def stroke_width(self):
        return self.width_spin.value()

    def fill_color(self):
        return qcolor_to_rgb(self.fill_btn.color()) if self.fill_chk.isChecked() else None

    def highlight_color(self):
        return qcolor_to_rgb(self.hl_btn.color())

    def date_format(self):
        i = self.date_fmt.currentIndex()
        if i == 2:
            import datetime
            d = datetime.date.today()
            return f"{d.day} {MONTHS[d.month - 1]} {d.year}"
        return ["%Y-%m-%d", "%d/%m/%Y"][i]

    # ------------------------------------------------------------ mises à jour
    VERSION_STYLES = {
        "update": "QToolButton#versionBtn{background:#3a1520;border:1px solid #ef4444;border-radius:9px;"
                  "padding:5px 12px;color:#ff6b6b;font-weight:700;}"
                  "QToolButton#versionBtn:hover{background:#4a1a28;}",
        "muted": "QToolButton#versionBtn{background:#1f2029;border:1px solid #2a2d3a;border-radius:9px;"
                 "padding:5px 12px;color:#7d84a0;}"
                 "QToolButton#versionBtn:hover{border-color:#4a4f68;color:#9aa0b4;}",
        "busy": "QToolButton#versionBtn{background:#2c2a4a;border:1px solid #8b7cff;border-radius:9px;"
                "padding:5px 12px;color:#d6d0ff;font-weight:600;}",
        "ready": "QToolButton#versionBtn{background:#12351f;border:1px solid #22c55e;border-radius:9px;"
                 "padding:5px 12px;color:#4ade80;font-weight:700;}"
                 "QToolButton#versionBtn:hover{background:#174527;}",
    }

    def _set_version_ui(self, text, style, ic, color, tip):
        self.version_btn.setText(text)
        self.version_btn.setStyleSheet(self.VERSION_STYLES[style])
        self.version_btn.setIcon(icon(ic, color))
        self.version_btn.setToolTip(tip)
        self.version_btn.setMinimumWidth(self.version_btn.sizeHint().width())  # jamais de texte tronqué

    def _cur(self):
        return updater.fmt(updater.parse_version(updater.VERSION))

    def check_updates(self):
        self._set_version_ui(f"{self._cur()} · vérification…", "muted", "mdi6.sync", "#7d84a0",
                             "Recherche d'une mise à jour sur GitHub…")
        self.version_btn.setEnabled(False)
        self._checker = updater.UpdateChecker(self)
        self._checker.done.connect(self._update_result)
        self._checker.start()

    def _update_result(self, state, latest, tag):
        self.version_btn.setEnabled(True)
        self.update_state = state
        self.update_latest, self.update_tag = latest, tag
        cur = self._cur()
        if state == "update":
            new = updater.fmt(latest)
            how = ("Cliquez pour télécharger, vérifier et installer la mise à jour."
                   if updater.can_self_update() else "Cliquez pour ouvrir la page de téléchargement (GitHub).")
            self._set_version_ui(f"Mettre à jour : {cur} → {new}", "update", "mdi6.update",
                                 "#ff6b6b", f"Version actuelle : {cur}\nDernière version : {new}\n\n{how}")
        elif state == "uptodate":
            self._set_version_ui(f"Version à jour {cur}", "muted", "mdi6.check-circle-outline", "#7d84a0",
                                 "Vous avez la dernière version. Cliquez pour vérifier de nouveau.")
        else:
            self._set_version_ui(f"{cur} · vérification impossible", "muted", "mdi6.cloud-off-outline",
                                 "#7d84a0", "Impossible de joindre GitHub (hors ligne ?). Cliquez pour réessayer.")

    def _open_releases_page(self):
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        QDesktopServices.openUrl(QUrl(updater.RELEASES_URL))  # adresse fixe, jamais issue du réseau

    def _version_clicked(self):
        if self.update_state == "store":
            self.toast("Les mises à jour sont gérées par le Microsoft Store")
            return
        if self.update_state == "ready":
            self.restart_app()
        elif self.update_state == "update":
            if not updater.can_self_update():
                self._open_releases_page()
                return
            new = updater.fmt(self.update_latest)
            r = QMessageBox.question(
                self, "Mise à jour", f"Installer la version {new} ?\n\n"
                "La mise à jour sera téléchargée depuis GitHub, sa signature et son empreinte seront "
                "vérifiées, puis elle remplacera la version actuelle.",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
            if r == QMessageBox.Yes:
                self.start_update()
        else:
            self.check_updates()

    def start_update(self):
        self.update_state = "busy"
        self.version_btn.setEnabled(False)
        self._set_version_ui("Préparation…", "busy", "mdi6.download", "#d6d0ff", "Mise à jour en cours…")
        self._installer = updater.UpdateInstaller(self.update_tag, self.update_latest, self)
        self._installer.stage.connect(lambda s: self.version_btn.setText(s))
        self._installer.progress.connect(lambda p: self.version_btn.setText(f"Téléchargement… {p} %"))
        self._installer.finished_ok.connect(self._update_installed)
        self._installer.failed.connect(self._update_failed)
        self._installer.start()

    def _update_installed(self, path):
        self.update_state = "ready"
        self.version_btn.setEnabled(True)
        new = updater.fmt(self.update_latest)
        self._set_version_ui(f"Redémarrer en {new}", "ready", "mdi6.restart", "#4ade80",
                             "Mise à jour installée et vérifiée. Cliquez pour redémarrer.")
        r = QMessageBox.question(self, "Mise à jour installée",
                                 f"La version {new} est installée et vérifiée ✔\n\nRedémarrer maintenant ?",
                                 QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
        if r == QMessageBox.Yes:
            self.restart_app()

    def _update_failed(self, msg):
        self.update_state = "update"
        self.version_btn.setEnabled(True)
        new = updater.fmt(self.update_latest)
        self._set_version_ui(f"Mettre à jour : {self._cur()} → {new}", "update", "mdi6.update",
                             "#ff6b6b", "La dernière tentative a échoué. Cliquez pour réessayer.")
        box = QMessageBox(QMessageBox.Warning, "Mise à jour", msg + "\n\nVotre version actuelle n'a pas été modifiée.",
                          QMessageBox.Close, self)
        page = box.addButton("Ouvrir la page de téléchargement", QMessageBox.ActionRole)
        box.exec()
        if box.clickedButton() is page:
            self._open_releases_page()

    def restart_app(self):
        """Ferme (en proposant d'enregistrer) puis relance l'exe mis à jour."""
        if not self.confirm_discard_all():
            return
        from PySide6.QtCore import QProcess, QProcessEnvironment
        args = [t.path for t in self.tabs if t.path and os.path.exists(t.path)]
        proc = QProcess()
        proc.setProgram(sys.executable)
        proc.setArguments(args)
        env = QProcessEnvironment.systemEnvironment()
        # Sinon le nouvel exe (PyInstaller onefile) réutilise le dossier temporaire de l'ancien,
        # qui est supprimé à sa fermeture -> plantage au démarrage.
        env.insert("PYINSTALLER_RESET_ENVIRONMENT", "1")
        proc.setProcessEnvironment(env)
        ok = proc.startDetached()
        if (ok[0] if isinstance(ok, tuple) else ok):
            self._skip_close_confirm = True
            self.close()
        else:
            QMessageBox.warning(self, APP, "Impossible de redémarrer automatiquement : relancez l'application.")

    def toast(self, msg, ms=4000):
        self.toast_lbl.setText(msg)
        self.toast_lbl.show()
        self.toast_timer.start(ms)

    def select_tool(self, key):
        self.tool_key = key
        b = self.tool_buttons.get(key)
        if b:
            b.setChecked(True)
        self.view.set_tool(key)
        self.hint.setText("  " + self.tool_hints.get(key, ""))
        if key in (V.SIGN, V.IMAGE) and self.doc:
            QTimer.singleShot(0, lambda: self.request_image(key))

    def request_image(self, tool):
        if tool == V.SIGN:
            dlg = SignatureDialog(self)
            if dlg.exec() and dlg.result_png:
                w, h = dlg.result_size
                self.view.set_pending_image(dlg.result_png, w, h)
                self.toast("Cliquez sur la page pour placer la signature (ou glissez pour choisir la taille)")
            else:
                self.select_tool(V.SELECT)
        else:
            fn, _ = QFileDialog.getOpenFileName(self, "Choisir une image", self._last_dir(),
                                                "Images (*.png *.jpg *.jpeg *.bmp *.gif *.webp)")
            if not fn:
                self.select_tool(V.SELECT)
                return
            img = QImage(fn)
            if img.isNull():
                QMessageBox.warning(self, APP, "Image illisible.")
                return
            from dialogs import image_to_png
            if img.width() > 2400:
                img = img.scaledToWidth(2400, Qt.SmoothTransformation)
            self.view.set_pending_image(image_to_png(img), img.width(), img.height())
            self.toast("Cliquez sur la page pour placer l'image (ou glissez pour choisir la taille)")

    def zoom_changed(self, z):
        self.zoom_lbl.setText(f"{round(z * 100)} %")

    def selection_changed(self, sel):
        self.b_del.setEnabled(bool(sel))
        if sel and self.doc:
            obj = self.view.find_item(*sel)
            if obj is None:
                return
            if sel[1] == "widget":
                name = C.WIDGET_NAMES.get(obj.field_type, "Champ")
                self.hint.setText(f"  {name} « {obj.field_name} » — glisser pour déplacer · poignée pour "
                                  f"redimensionner · double-clic : propriétés · Suppr : supprimer")
            else:
                self.hint.setText(f"  Élément sélectionné ({obj.type[1]}) — glisser pour déplacer · "
                                  f"double-clic : modifier · Suppr : supprimer")
        else:
            self.hint.setText("  " + self.tool_hints.get(self.view.tool, ""))

    def _update_enabled(self):
        has = self.doc is not None
        for b in (self.b_save, self.b_saveas, self.b_flat, self.b_print, self.b_zin, self.b_zout, self.b_fit,
                  *self.page_btns):
            b.setEnabled(has)
        self.b_undo.setEnabled(bool(self.undo_stack))
        self.b_redo.setEnabled(bool(self.redo_stack))
        self.b_del.setEnabled(bool(self.view.sel))
        for b in self.tool_buttons.values():
            b.setEnabled(has)
        self.page_spin.setEnabled(has)
        name = self.cur.title() if has else ""
        if has:
            i = self._tab_index(self.cur)
            self.tabbar.setTabText(i, ("● " if self.dirty else "") + name)
            self.tabbar.setTabToolTip(i, self.path or "Document non enregistré")
        self.file_lbl.setText(("●  " if self.dirty else "") + name)
        self.setWindowTitle(f"{name}{' *' if self.dirty else ''} — {APP}" if has else APP)

    # ------------------------------------------------------------ fichiers
    def _last_dir(self):
        return self.settings.value("lastdir", os.path.expanduser("~/Documents"))

    def open_dialog(self):
        files, _ = QFileDialog.getOpenFileNames(self, "Ouvrir un ou plusieurs PDF", self._last_dir(),
                                                "Documents PDF (*.pdf);;Images (*.png *.jpg *.jpeg);;Tous (*.*)")
        for fn in files:
            self.open_path(fn)

    def open_path(self, fn, confirmed=False):
        """Ouvre le fichier dans un nouvel onglet (ou affiche l'onglet s'il est déjà ouvert)."""
        existing = self.find_tab(fn)
        if existing:
            self.activate(existing)
            return
        path = None
        try:
            with open(fn, "rb") as f:
                data = f.read()
            ext = os.path.splitext(fn)[1].lower().lstrip(".") or "pdf"
            doc = pymupdf.open(stream=data, filetype=ext if ext != "pdf" else "pdf")
            if doc.needs_pass:
                while True:
                    pw, ok = QInputDialog.getText(self, "Document protégé",
                                                  "Ce PDF est protégé. Mot de passe :", QLineEdit.Password)
                    if not ok:
                        return
                    if doc.authenticate(pw):
                        doc = pymupdf.open("pdf", doc.tobytes())
                        break
            if not doc.is_pdf:
                doc = pymupdf.open("pdf", doc.convert_to_pdf())
                fn = os.path.splitext(fn)[0] + ".pdf"
            else:
                path = fn
        except Exception as e:
            QMessageBox.critical(self, APP, f"Impossible d'ouvrir le fichier :\n{e}")
            return
        self.settings.setValue("lastdir", os.path.dirname(fn))
        if path:
            rec = [p for p in (self.settings.value("recent", []) or []) if p != fn]
            self.settings.setValue("recent", [fn] + rec[:7])
        self._set_doc(doc, path)
        self.view.fit_width() if self.view.viewport().width() < 900 else None

    def new_doc(self):
        doc = pymupdf.open()
        doc.new_page(width=612, height=792)
        self._set_doc(doc, None)
        self.dirty = True
        self._update_enabled()

    def _set_doc(self, doc, path):
        """Nouveau document : toujours dans un nouvel onglet."""
        tab = self.add_tab(doc, path)
        tab.view.set_document(doc)
        self.rebuild_thumbs()
        self.page_total.setText(f"/ {len(doc)}")
        self.page_spin.setMaximum(len(doc))
        self.zoom_changed(self.view.zoom)
        self._update_enabled()
        self.select_tool(V.SELECT)

    def _output_bytes(self, flatten=False):
        self.view.close_inline(True)
        tmp = pymupdf.open("pdf", self.doc.tobytes())
        if flatten:
            tmp.bake(annots=True, widgets=True)
        try:
            tmp.subset_fonts()
        except Exception:
            pass
        return tmp.tobytes(garbage=3, deflate=True, clean=False)

    def _write(self, fn, data):
        tmp = fn + ".tmp~"
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, fn)

    def save(self):
        if not self.doc:
            return False
        if not self.path:
            return self.save_as()
        try:
            self._write(self.path, self._output_bytes())
        except Exception as e:
            QMessageBox.critical(self, APP, f"Échec de l'enregistrement :\n{e}\n\n"
                                            "Le fichier est peut-être ouvert dans un autre programme.")
            return False
        self.dirty = False
        self._update_enabled()
        self.toast("Enregistré ✔")
        return True

    def save_as(self):
        if not self.doc:
            return False
        start = self.path or os.path.join(self._last_dir(), "document.pdf")
        fn, _ = QFileDialog.getSaveFileName(self, "Enregistrer sous", start, "Documents PDF (*.pdf)")
        if not fn:
            return False
        if not fn.lower().endswith(".pdf"):
            fn += ".pdf"
        self.path = fn
        self.settings.setValue("lastdir", os.path.dirname(fn))
        rec = [p for p in (self.settings.value("recent", []) or []) if p != fn]
        self.settings.setValue("recent", [fn] + rec[:7])
        return self.save()

    def export_flat(self):
        if not self.doc:
            return
        base = os.path.splitext(self.path or os.path.join(self._last_dir(), "document"))[0]
        fn, _ = QFileDialog.getSaveFileName(self, "Exporter une copie aplatie", base + "_final.pdf",
                                            "Documents PDF (*.pdf)")
        if not fn:
            return
        try:
            self._write(fn, self._output_bytes(flatten=True))
            self.toast("Copie aplatie exportée ✔")
        except Exception as e:
            QMessageBox.critical(self, APP, f"Échec de l'exportation :\n{e}")

    def print_doc(self):
        if not self.doc:
            return
        from PySide6.QtPrintSupport import QPrintDialog, QPrinter
        printer = QPrinter(QPrinter.HighResolution)
        dlg = QPrintDialog(printer, self)
        if dlg.exec() != QPrintDialog.Accepted:
            return
        p = QPainter()
        if not p.begin(printer):
            return
        n = len(self.doc)
        for i, page in enumerate(self.doc):
            if i:
                printer.newPage()
            pix = page.get_pixmap(dpi=200, annots=True, alpha=False)
            img = QImage(pix.samples, pix.width, pix.height, pix.stride, QImage.Format_RGB888)
            area = p.viewport()
            sz = img.size().scaled(area.size(), Qt.KeepAspectRatio)
            p.setViewport(area.x(), area.y(), sz.width(), sz.height())
            p.setWindow(img.rect())
            p.drawImage(0, 0, img)
            p.setViewport(area)
            p.setWindow(area)
        p.end()
        self.toast("Envoyé à l'imprimante ✔")

    def confirm_discard(self):
        if not self.doc or not self.dirty:
            return True
        r = QMessageBox.question(self, APP, "Le document a été modifié. Enregistrer les changements ?",
                                 QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel, QMessageBox.Save)
        if r == QMessageBox.Save:
            return self.save()
        return r == QMessageBox.Discard

    def confirm_discard_all(self):
        """Propose d'enregistrer chaque onglet modifié. False si l'utilisateur annule."""
        for tab in list(self.tabs):
            if tab.dirty:
                self.activate(tab)
                if not self.confirm_discard():
                    return False
                tab.dirty = False  # déjà traité : ne plus redemander
                self._update_enabled()
        return True

    def closeEvent(self, e):
        if getattr(self, "_skip_close_confirm", False) or self.confirm_discard_all():
            e.accept()
        else:
            e.ignore()

    @staticmethod
    def _dropped_files(e):
        if not e.mimeData().hasUrls():
            return []
        return [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()
                and u.toLocalFile().lower().endswith(PDF_DROP_EXT) and os.path.isfile(u.toLocalFile())]

    def dragEnterEvent(self, e):
        if self._dropped_files(e):
            e.acceptProposedAction()

    def dropEvent(self, e):
        for fn in self._dropped_files(e):  # glissé sur la page : chaque fichier dans son onglet
            self.open_path(fn)

    # ------------------------------------------------------------ modifications
    def do(self, fn, pages=None, keep_selection=False):
        """Exécute une modification avec point d'annulation."""
        if not self.doc:
            return
        snap = self.doc.tobytes()
        track = pages[0] if (pages and len(pages) == 1 and not keep_selection) else None
        before = self._object_ids(track) if track is not None else None
        try:
            fn()
        except Exception as e:
            traceback.print_exc()
            self.doc = pymupdf.open("pdf", snap)
            self.view.set_document(self.doc, keep_pos=True)
            QMessageBox.warning(self, APP, f"L'opération a échoué :\n{e}")
            return
        self.undo_stack.append(snap)
        if len(self.undo_stack) > 40:
            self.undo_stack.pop(0)
        self.redo_stack.clear()
        self.dirty = True
        new_sel = None
        if before is not None and track < len(self.doc):
            new = self._object_ids(track) - before
            if new:  # sélectionne l'objet qu'on vient de placer → poignées visibles tout de suite
                kind, xref = max(new, key=lambda t: t[1])
                new_sel = (track, kind, xref)
        if not keep_selection:
            self.view.sel = new_sel
        self.view.refresh_pages(pages)
        if not keep_selection:
            self.selection_changed(new_sel)
        self.refresh_thumbs(pages)
        self._update_enabled()
        if self.view.tool in (V.SIGN, V.IMAGE) and self.view.pending_image:
            self.select_tool(V.SELECT)

    def _object_ids(self, i):
        page = self.doc[i]
        ids = {("annot", a.xref) for a in page.annots() if a.type[0] != pymupdf.PDF_ANNOT_POPUP}
        ids |= {("widget", w.xref) for w in page.widgets()}
        return ids

    def _restore(self, data):
        self.doc = pymupdf.open("pdf", data)
        self.view.set_document(self.doc, keep_pos=True)
        self.rebuild_thumbs()
        self.page_total.setText(f"/ {len(self.doc)}")
        self.page_spin.setMaximum(len(self.doc))
        self.dirty = True
        self._update_enabled()

    def undo(self):
        if not self.undo_stack or not self.doc:
            return
        self.view.close_inline(False)
        self.redo_stack.append(self.doc.tobytes())
        self._restore(self.undo_stack.pop())
        self.toast("Annulé")

    def redo(self):
        if not self.redo_stack or not self.doc:
            return
        self.undo_stack.append(self.doc.tobytes())
        self._restore(self.redo_stack.pop())
        self.toast("Rétabli")

    # ------------------------------------------------------------ pages
    def cur_page(self):
        return max(0, self.view.current_page)

    def _pages_changed(self, goto=None):
        self.page_total.setText(f"/ {len(self.doc)}")
        self.page_spin.setMaximum(len(self.doc))
        self.rebuild_thumbs()
        if goto is not None:
            QTimer.singleShot(50, lambda: self.view.go_to_page(goto))

    def rotate_page(self, deg):
        i = self.cur_page()
        self.do(lambda: self.doc[i].set_rotation((self.doc[i].rotation + deg) % 360), None)
        self._pages_changed(i)

    def move_page(self, d):
        i = self.cur_page()
        j = i + d
        if not (0 <= j < len(self.doc)):
            return
        if d < 0:
            self.do(lambda: self.doc.move_page(i, j), None)
        else:
            self.do(lambda: self.doc.move_page(i, j + 1 if j + 1 < len(self.doc) else -1), None)
        self._pages_changed(j)

    def insert_blank(self):
        i = self.cur_page()
        r = self.doc[i].rect
        self.do(lambda: self.doc.new_page(i + 1, width=r.width, height=r.height), None)
        self._pages_changed(i + 1)

    def duplicate_page(self):
        i = self.cur_page()
        self.do(lambda: self.doc.fullcopy_page(i, i + 1 if i + 1 < len(self.doc) else -1), None)
        self._pages_changed(i + 1)

    def delete_page(self):
        if len(self.doc) <= 1:
            QMessageBox.information(self, APP, "Impossible de supprimer la seule page du document.")
            return
        i = self.cur_page()
        if QMessageBox.question(self, APP, f"Supprimer la page {i + 1} ?") != QMessageBox.Yes:
            return
        self.do(lambda: self.doc.delete_page(i), None)
        self._pages_changed(min(i, len(self.doc) - 1))

    def merge_pdf(self):
        fn, _ = QFileDialog.getOpenFileName(self, "Insérer un PDF", self._last_dir(), "Documents PDF (*.pdf)")
        if not fn:
            return
        try:
            other = pymupdf.open(fn)
        except Exception as e:
            QMessageBox.critical(self, APP, str(e))
            return
        i = self.cur_page()
        self.do(lambda: self.doc.insert_pdf(other, start_at=i + 1), None)
        self._pages_changed(i + 1)

    def insert_files(self, files, at):
        """Insère les pages de `files` (PDF ou images) avant la page `at` du document actif."""
        others, bad = [], []
        for fn in files:
            try:
                d = pymupdf.open(fn)
                if d.needs_pass:
                    raise ValueError("document protégé par mot de passe")
                if not d.is_pdf:
                    d = pymupdf.open("pdf", d.convert_to_pdf())
                others.append(d)
            except Exception as e:
                bad.append(f"{os.path.basename(fn)} : {e}")
        if bad:
            QMessageBox.warning(self, APP, "Impossible d'ajouter :\n" + "\n".join(bad))
        if not others:
            return
        at = max(0, min(at, len(self.doc)))
        total = sum(len(d) for d in others)

        def run():
            pos = at
            for d in others:
                self.doc.insert_pdf(d, start_at=pos if pos < len(self.doc) else -1)
                pos += len(d)
        self.do(run, None)
        self._pages_changed(at)
        self.toast(f"{total} page{'s' if total > 1 else ''} ajoutée{'s' if total > 1 else ''} ✔")

    # ------------------------------------------------------------ miniatures
    def rebuild_thumbs(self):
        self.thumbs.blockSignals(True)
        self.thumbs.clear()
        if self.doc:
            ph = QPixmap(130, 170)
            ph.fill(QColor("#2a2d3a"))
            for i in range(len(self.doc)):
                it = QListWidgetItem(QIcon(ph), str(i + 1))
                it.setTextAlignment(Qt.AlignHCenter)
                self.thumbs.addItem(it)
            self.thumb_queue = list(range(len(self.doc)))
            self.thumb_timer.start()
            self.thumbs.setCurrentRow(min(self.cur_page(), len(self.doc) - 1))
        self.thumbs.blockSignals(False)

    def refresh_thumbs(self, pages):
        if pages is None:
            self.rebuild_thumbs()
            return
        for i in pages:
            if i not in self.thumb_queue:
                self.thumb_queue.insert(0, i)
        self.thumb_timer.start()

    def _thumb_step(self):
        if not self.thumb_queue or not self.doc:
            self.thumb_timer.stop()
            return
        i = self.thumb_queue.pop(0)
        if i >= len(self.doc) or i >= self.thumbs.count():
            return
        page = self.doc[i]
        s = 130 / max(page.rect.width, page.rect.height * 130 / 170)
        pix = page.get_pixmap(matrix=pymupdf.Matrix(s, s), annots=True, alpha=False)
        img = QImage(pix.samples, pix.width, pix.height, pix.stride, QImage.Format_RGB888).copy()
        self.thumbs.item(i).setIcon(QIcon(QPixmap.fromImage(img)))

    def _thumb_clicked(self, row):
        if row >= 0 and self.thumbs.hasFocus():
            self.view.go_to_page(row)

    def _page_changed(self, i):
        self.page_spin.blockSignals(True)
        self.page_spin.setValue(i + 1)
        self.page_spin.blockSignals(False)
        self.thumbs.blockSignals(True)
        self.thumbs.setCurrentRow(i)
        self.thumbs.blockSignals(False)


def main():
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setApplicationName(APP)
    app.setStyle("Fusion")
    from PySide6.QtGui import QPalette
    pal = QPalette()
    for role, col in ((QPalette.Window, "#1b1c24"), (QPalette.WindowText, TEXT), (QPalette.Base, "#12131a"),
                      (QPalette.AlternateBase, "#1e2029"), (QPalette.Text, TEXT), (QPalette.Button, "#262935"),
                      (QPalette.ButtonText, TEXT), (QPalette.Highlight, "#7d6bff"),
                      (QPalette.HighlightedText, "#ffffff"), (QPalette.ToolTipBase, "#262935"),
                      (QPalette.ToolTipText, TEXT), (QPalette.PlaceholderText, "#6b7088")):
        pal.setColor(role, QColor(col))
    app.setPalette(pal)
    app.setStyleSheet(build_style())
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    ico = os.path.join(base, "app.ico")
    if os.path.exists(ico):
        app.setWindowIcon(QIcon(ico))
    w = MainWindow()
    w.show()
    args = [a for a in sys.argv[1:] if os.path.isfile(a)]
    if args:
        QTimer.singleShot(100, lambda: [w.open_path(a) for a in args])
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
