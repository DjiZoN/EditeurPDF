"""Vue des pages PDF + gestion des outils à la souris."""
import datetime
import math

import pymupdf
from PySide6.QtCore import Qt, QPointF, QRectF, QTimer, Signal
from PySide6.QtGui import (QBrush, QColor, QCursor, QFont, QFontMetricsF, QImage, QPainter, QPainterPath,
                           QPen, QPixmap, QTransform)
from PySide6.QtWidgets import (QComboBox, QGraphicsItem, QGraphicsPathItem, QGraphicsPixmapItem,
                               QGraphicsRectItem, QGraphicsLineItem, QGraphicsScene, QGraphicsView,
                               QInputDialog, QLineEdit, QMenu, QMessageBox, QFrame, QPlainTextEdit)

import pdf_core as C
from dialogs import FieldDialog, TextDialog, qcolor_to_rgb, rgb_to_qcolor

GAP = 24
ACCENT = QColor("#8b7cff")
WT = pymupdf

# outils
SELECT, FILL, EDIT_TEXT, ADD_TEXT, SIGN, IMAGE, DATE, CHECK, CROSS = (
    "select", "fill", "edit_text", "add_text", "sign", "image", "date", "check", "cross")
F_TEXT, F_CHECK, F_RADIO, F_COMBO, F_LIST = "f_text", "f_check", "f_radio", "f_combo", "f_list"
HIGHLIGHT, UNDERLINE, STRIKE, NOTE, PEN = "highlight", "underline", "strike", "note", "pen"
RECT, ELLIPSE, LINE, ARROW, WHITEOUT, REDACT = "rect", "ellipse", "line", "arrow", "whiteout", "redact"

HANDLE_ZONES = ("tl", "t", "tr", "l", "r", "bl", "b", "br")
ZONE_CURSORS = {"tl": Qt.SizeFDiagCursor, "br": Qt.SizeFDiagCursor, "tr": Qt.SizeBDiagCursor,
                "bl": Qt.SizeBDiagCursor, "l": Qt.SizeHorCursor, "r": Qt.SizeHorCursor,
                "t": Qt.SizeVerCursor, "b": Qt.SizeVerCursor}

DRAG_RECT_TOOLS = {F_TEXT, F_COMBO, F_LIST, RECT, ELLIPSE, WHITEOUT, REDACT, HIGHLIGHT, UNDERLINE,
                   STRIKE, SIGN, IMAGE}
LINE_TOOLS = {LINE, ARROW}
CLICK_TOOLS = {ADD_TEXT, NOTE, DATE, CHECK, CROSS, F_CHECK, F_RADIO, EDIT_TEXT}


QT_FAMILY = {"Helvetica / Arial": "Arial", "Times New Roman": "Times New Roman", "Courier New": "Courier New"}


class InlineTextEdit(QPlainTextEdit):
    """Zone de saisie posée directement sur la page."""

    def __init__(self, view):
        super().__init__(view.viewport())
        self.view = view
        self.setObjectName("inlineText")
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.document().setDocumentMargin(2)
        self.setPlaceholderText("Tapez votre texte…")
        self.textChanged.connect(self.fit)

    def apply_style(self, family, size, color, zoom):
        fam = QT_FAMILY.get(family, "Arial")
        px = max(6, round(size * zoom))
        f = QFont(fam)
        f.setPixelSize(px)
        self.setFont(f)
        # la feuille de style globale (« * { font-size } ») écraserait setFont : on fixe la police ici
        self.setStyleSheet(f"QPlainTextEdit#inlineText {{ color: {color.name()}; "
                           f"font-family: '{fam}'; font-size: {px}px; }}")
        self.fit()

    def fit(self):
        fm = QFontMetricsF(self.font())
        lines = self.toPlainText().split("\n")
        w = max([fm.horizontalAdvance(l) for l in lines] + [fm.horizontalAdvance("Tapez votre texte…")])
        self.resize(int(w + fm.averageCharWidth() * 2 + 14), int(fm.lineSpacing() * len(lines) + 12))

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.view.close_inline(commit=False)
            return
        if e.key() in (Qt.Key_Return, Qt.Key_Enter) and e.modifiers() & Qt.ControlModifier:
            self.view.close_inline(commit=True)
            return
        super().keyPressEvent(e)


class PdfView(QGraphicsView):
    pageChanged = Signal(int)
    modified = Signal(object)  # set de pages modifiées ou None (tout)

    def __init__(self, win):
        super().__init__()
        self.win = win
        self.doc = None
        self.zoom = 1.25
        self.tool = SELECT
        self.pages = []
        self.scene_ = QGraphicsScene(self)
        self.setScene(self.scene_)
        self.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        self.setBackgroundBrush(QColor("#111218"))
        self.setDragMode(QGraphicsView.NoDrag)
        self.setMouseTracking(True)
        self.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
        self.setFrameShape(QGraphicsView.NoFrame)
        self.setViewportUpdateMode(QGraphicsView.SmartViewportUpdate)
        self.render_timer = QTimer(self, singleShot=True, interval=30, timeout=self.render_visible)
        self.verticalScrollBar().valueChanged.connect(self._scrolled)
        self.horizontalScrollBar().valueChanged.connect(self._scrolled)
        self.span_cache = {}
        self.hover_items = []
        self.sel = None          # (page, kind, xref)
        self.sel_items = []
        self.drag = None
        self.temp = None
        self.pending_image = None   # (png, w, h)
        self.ghost = None
        self.inline = None
        self.float_item = None
        self.last_radio_group = "Question1"
        self.current_page = 0

    # ----------------------------------------------------------- document
    def set_document(self, doc, keep_pos=False):
        v = self.verticalScrollBar().value() if keep_pos else 0
        self.close_inline(commit=False)
        self.doc = doc
        self.sel = None
        self.span_cache.clear()
        self.layout_pages()
        if keep_pos:
            self.verticalScrollBar().setValue(v)

    def layout_pages(self):
        self.close_inline(commit=True)
        self.float_item = None
        self.clear_overlays()
        self.scene_.clear()
        self.hover_items = []
        self.sel_items = []
        self.temp = None
        self.ghost = None
        self.pages = []
        if not self.doc:
            return
        y = 0.0
        maxw = 0.0
        for i, page in enumerate(self.doc):
            r = page.rect
            w, h = r.width * self.zoom, r.height * self.zoom
            x = -w / 2
            shadow = QGraphicsRectItem(QRectF(x + 3, y + 5, w, h))
            shadow.setBrush(QColor(0, 0, 0, 110))
            shadow.setPen(Qt.NoPen)
            bg = QGraphicsRectItem(QRectF(x, y, w, h))
            bg.setBrush(QColor("white"))
            bg.setPen(Qt.NoPen)
            pix = QGraphicsPixmapItem()
            pix.setPos(x, y)
            pix.setTransformationMode(Qt.SmoothTransformation)
            for it in (shadow, bg, pix):
                self.scene_.addItem(it)
            self.pages.append({"pos": QPointF(x, y), "w": w, "h": h, "pix": pix, "z": None})
            y += h + GAP
            maxw = max(maxw, w)
        self.scene_.setSceneRect(QRectF(-maxw / 2 - 40, -GAP, maxw + 80, y + GAP))
        self.render_timer.start()

    def refresh_pages(self, pages=None):
        """Re-rend les pages modifiées (None = toutes)."""
        if not self.doc:
            return
        if pages is None or any(i >= len(self.pages) for i in pages) or len(self.pages) != len(self.doc):
            self.layout_pages()
            self.span_cache.clear()
        else:
            for i in pages:
                self.pages[i]["z"] = None
                self.span_cache.pop(i, None)
            self.render_timer.start()
        self.update_selection_overlay()

    def _scrolled(self, *_):
        self.render_timer.start()
        self.position_inline()
        cp = self.page_at_view_center()
        if cp != self.current_page and cp >= 0:
            self.current_page = cp
            self.pageChanged.emit(cp)

    def page_at_view_center(self):
        if not self.pages:
            return -1
        c = self.mapToScene(self.viewport().rect().center())
        best, bd = 0, 1e18
        for i, p in enumerate(self.pages):
            top, bot = p["pos"].y(), p["pos"].y() + p["h"]
            d = 0 if top <= c.y() <= bot else min(abs(c.y() - top), abs(c.y() - bot))
            if d < bd:
                best, bd = i, d
        return best

    def render_visible(self):
        if not self.doc:
            return
        vis = self.mapToScene(self.viewport().rect()).boundingRect()
        near = vis.adjusted(0, -vis.height(), 0, vis.height())
        far = vis.adjusted(0, -4 * vis.height(), 0, 4 * vis.height())
        dpr = self.devicePixelRatioF()
        for i, p in enumerate(self.pages):
            r = QRectF(p["pos"].x(), p["pos"].y(), p["w"], p["h"])
            if r.intersects(near):
                if p["z"] != self.zoom:
                    self._render_page(i, dpr)
            elif not r.intersects(far) and p["z"] is not None:
                p["pix"].setPixmap(QPixmap())
                p["z"] = None

    def _render_page(self, i, dpr):
        p = self.pages[i]
        page = self.doc[i]
        s = self.zoom * dpr
        pix = page.get_pixmap(matrix=pymupdf.Matrix(s, s), annots=True, alpha=False)
        img = QImage(pix.samples, pix.width, pix.height, pix.stride, QImage.Format_RGB888).copy()
        qp = QPixmap.fromImage(img)
        qp.setDevicePixelRatio(dpr)
        p["pix"].setPixmap(qp)
        p["z"] = self.zoom

    def set_zoom(self, z, anchor=None):
        z = max(0.25, min(6.0, z))
        if abs(z - self.zoom) < 1e-3 or not self.doc:
            self.zoom = z
            return
        page = self.page_at_view_center()
        frac = 0.0
        if page >= 0:
            c = self.mapToScene(self.viewport().rect().center())
            p = self.pages[page]
            frac = (c.y() - p["pos"].y()) / max(1, p["h"])
        self.zoom = z
        self.layout_pages()
        if page >= 0:
            p = self.pages[page]
            self.centerOn(0, p["pos"].y() + frac * p["h"])
        self.update_selection_overlay()
        self.win.zoom_changed(z)

    def fit_width(self):
        if not self.doc:
            return
        w = max(p.rect.width for p in self.doc)
        self.set_zoom((self.viewport().width() - 60) / w)

    def go_to_page(self, i):
        if 0 <= i < len(self.pages):
            p = self.pages[i]
            self.verticalScrollBar().setValue(int(self.mapFromScene(0, p["pos"].y() - 12).y()
                                                  + self.verticalScrollBar().value()))

    # ----------------------------------------------------------- coordonnées
    def page_at(self, sp):
        for i, p in enumerate(self.pages):
            if QRectF(p["pos"].x(), p["pos"].y(), p["w"], p["h"]).contains(sp):
                return i
        return -1

    def to_pdf(self, i, sp):
        p = self.pages[i]
        vis = pymupdf.Point((sp.x() - p["pos"].x()) / self.zoom, (sp.y() - p["pos"].y()) / self.zoom)
        return vis * self.doc[i].derotation_matrix

    def to_scene(self, i, pt):
        p = self.pages[i]
        v = pymupdf.Point(pt) * self.doc[i].rotation_matrix
        return QPointF(p["pos"].x() + v.x * self.zoom, p["pos"].y() + v.y * self.zoom)

    def rect_to_scene(self, i, r):
        r = pymupdf.Rect(r)
        a, b = self.to_scene(i, r.tl), self.to_scene(i, r.br)
        return QRectF(a, b).normalized()

    def rect_to_pdf(self, i, qr):
        a, b = self.to_pdf(i, qr.topLeft()), self.to_pdf(i, qr.bottomRight())
        return pymupdf.Rect(a, b).normalize()

    def clamp_to_page(self, i, sp):
        p = self.pages[i]
        return QPointF(min(max(sp.x(), p["pos"].x()), p["pos"].x() + p["w"]),
                       min(max(sp.y(), p["pos"].y()), p["pos"].y() + p["h"]))

    # ----------------------------------------------------------- outils
    def set_tool(self, tool):
        self.close_inline(commit=True)
        self.tool = tool
        self.clear_hover()
        if tool != SELECT:
            self.set_selection(None)
        if tool not in (SIGN, IMAGE):
            self.pending_image = None
            self._remove_ghost()
        self.viewport().setCursor(self.tool_cursor())

    def tool_cursor(self):
        return {SELECT: Qt.ArrowCursor, FILL: Qt.PointingHandCursor, EDIT_TEXT: Qt.IBeamCursor,
                ADD_TEXT: Qt.IBeamCursor}.get(self.tool, Qt.CrossCursor)

    def set_pending_image(self, png, w, h):
        self.pending_image = (png, w, h)
        self._remove_ghost()
        pm = QPixmap()
        pm.loadFromData(png)
        self.ghost = QGraphicsPixmapItem(pm)
        self.ghost.setOpacity(0.55)
        self.ghost.setZValue(50)
        self.ghost.setVisible(False)
        self.scene_.addItem(self.ghost)
        self._ghost_scale()

    def _ghost_scale(self):
        if self.ghost and self.pending_image:
            _, w, h = self.pending_image
            tw = self._default_img_width(w, h) * self.zoom
            self.ghost.setScale(tw / max(1, self.ghost.pixmap().width()))

    def _default_img_width(self, w, h):
        if self.tool == SIGN:
            return min(170.0, 55.0 * w / max(1, h))
        return min(250.0, float(w))

    def _remove_ghost(self):
        if self.ghost is not None:
            try:
                self.scene_.removeItem(self.ghost)
            except RuntimeError:
                pass
            self.ghost = None

    # ----------------------------------------------------------- overlays
    def clear_overlays(self):
        self.clear_hover()
        for it in self.sel_items:
            try:
                self.scene_.removeItem(it)
            except RuntimeError:
                pass
        self.sel_items = []

    def clear_hover(self):
        for it in self.hover_items:
            try:
                self.scene_.removeItem(it)
            except RuntimeError:
                pass
        self.hover_items = []

    def spans(self, i):
        if i not in self.span_cache:
            self.span_cache[i] = C.page_spans(self.doc[i])
        return self.span_cache[i]

    def span_at(self, i, pt):
        best = None
        for r, s, d in self.spans(i):
            if (r + (-1, -1, 1, 1)).contains(pt):
                if best is None or r.get_area() < best[0].get_area():
                    best = (r, s, d)
        return best

    def show_hover_rect(self, qr, color=ACCENT, fill_alpha=40, dash=False):
        self.clear_hover()
        it = QGraphicsRectItem(qr)
        c = QColor(color)
        pen = QPen(c, 1.5)
        pen.setCosmetic(True)
        if dash:
            pen.setStyle(Qt.DashLine)
        it.setPen(pen)
        c.setAlpha(fill_alpha)
        it.setBrush(c)
        it.setZValue(20)
        self.scene_.addItem(it)
        self.hover_items.append(it)

    # ---- sélection
    def find_item(self, i, kind, xref):
        page = self.doc[i]
        it = page.widgets() if kind == "widget" else page.annots()
        for obj in it:
            if obj.xref == xref:
                obj._keep_page = page  # garde la page vivante (sinon l'objet est « détaché »)
                return obj
        return None

    def hit_candidates(self, i, pt):
        """Objets sous le point : annotations d'abord (texte, signatures, formes), puis champs ;
        du plus petit au plus grand. Les éléments masqués sont ignorés."""
        page = self.doc[i]
        annots, widgets = [], []
        for a in page.annots():
            if a.type[0] == pymupdf.PDF_ANNOT_POPUP or a.flags & pymupdf.PDF_ANNOT_IS_HIDDEN:
                continue
            if (a.rect + (-2, -2, 2, 2)).contains(pt):
                annots.append((a.rect.get_area(), (i, "annot", a.xref)))
        for w in page.widgets():
            try:
                if w._annot.flags & pymupdf.PDF_ANNOT_IS_HIDDEN:
                    continue
            except Exception:
                pass
            if (w.rect + (-2, -2, 2, 2)).contains(pt):
                widgets.append((w.rect.get_area(), (i, "widget", w.xref)))
        annots.sort(key=lambda t: t[0])
        widgets.sort(key=lambda t: t[0])
        return [h for _, h in annots] + [h for _, h in widgets]

    def hit_test(self, i, pt, cycle=False):
        hits = self.hit_candidates(i, pt)
        if not hits:
            return None
        if self.sel in hits:
            if cycle:  # Alt+clic : objet suivant sous le curseur
                return hits[(hits.index(self.sel) + 1) % len(hits)]
            if self.tool == SELECT:
                return self.sel  # garde la sélection (permet de la déplacer)
        return hits[0]

    def set_selection(self, sel):
        self.sel = sel
        self.update_selection_overlay()
        self.win.selection_changed(sel)

    def selection_rect(self):
        if not self.sel or not self.doc:
            return None
        i, kind, xref = self.sel
        if i >= len(self.doc):
            return None
        obj = self.find_item(i, kind, xref)
        if obj is None:
            return None
        return self.rect_to_scene(i, obj.rect)

    def update_selection_overlay(self):
        for it in self.sel_items:
            try:
                self.scene_.removeItem(it)
            except RuntimeError:
                pass
        self.sel_items = []
        qr = self.selection_rect()
        if qr is None:
            if self.sel:
                self.sel = None
                self.win.selection_changed(None)
            return
        qr = qr.adjusted(-3, -3, 3, 3)
        box = QGraphicsRectItem(qr)
        pen = QPen(ACCENT, 1.6, Qt.DashLine)
        pen.setCosmetic(True)
        box.setPen(pen)
        box.setBrush(QColor(139, 124, 255, 25))
        box.setZValue(30)
        self.scene_.addItem(box)
        self.sel_items.append(box)
        if self.can_resize():
            for _z in HANDLE_ZONES:
                h = QGraphicsRectItem()
                h.setBrush(ACCENT)
                h.setPen(QPen(QColor("white"), 1))
                h.setZValue(31)
                self.scene_.addItem(h)
                self.sel_items.append(h)
            self._place_handles(qr)

    def _place_handles(self, box):
        """Positionne la boîte et les 8 poignées autour du rectangle `box` (déjà élargi)."""
        if not self.sel_items:
            return
        self.sel_items[0].setRect(box)
        for it, z in zip(self.sel_items[1:], HANDLE_ZONES):
            x = box.left() if "l" in z else box.right() if "r" in z else box.center().x()
            y = box.top() if "t" in z else box.bottom() if "b" in z else box.center().y()
            it.setRect(QRectF(x - 4.5, y - 4.5, 9, 9))

    def handle_zone(self, sp):
        """Coin ou côté du cadre de sélection sous le point (None sinon)."""
        if not self.sel or not self.can_resize():
            return None
        qr = self.selection_rect()
        if qr is None:
            return None
        box = qr.adjusted(-3, -3, 3, 3)
        tol = 7.0
        if not box.adjusted(-tol, -tol, tol, tol).contains(sp):
            return None
        near_l, near_r = abs(sp.x() - box.left()) <= tol, abs(sp.x() - box.right()) <= tol
        near_t, near_b = abs(sp.y() - box.top()) <= tol, abs(sp.y() - box.bottom()) <= tol
        z = ("t" if near_t else "b" if near_b else "") + ("l" if near_l else "r" if near_r else "")
        return z or None

    @staticmethod
    def resize_rect(orig, zone, delta, ratio=None, minimum=6.0):
        l, t, r, b = orig.left(), orig.top(), orig.right(), orig.bottom()
        if "l" in zone:
            l = min(l + delta.x(), r - minimum)
        if "r" in zone:
            r = max(r + delta.x(), l + minimum)
        if "t" in zone:
            t = min(t + delta.y(), b - minimum)
        if "b" in zone:
            b = max(b + delta.y(), t + minimum)
        if ratio:
            if zone in ("t", "b"):
                r = l + (b - t) / ratio
            else:
                h = (r - l) * ratio
                if "t" in zone:
                    t = b - h
                else:
                    b = t + h
        return QRectF(QPointF(l, t), QPointF(r, b))

    def can_resize(self):
        if not self.sel:
            return False
        i, kind, xref = self.sel
        if kind == "widget":
            return True
        a = self.find_item(i, kind, xref)
        return a is not None and a.type[0] in (pymupdf.PDF_ANNOT_SQUARE, pymupdf.PDF_ANNOT_CIRCLE,
                                                pymupdf.PDF_ANNOT_FREE_TEXT, pymupdf.PDF_ANNOT_STAMP,
                                                pymupdf.PDF_ANNOT_INK)

    def can_move(self):
        if not self.sel:
            return False
        i, kind, xref = self.sel
        if kind == "widget":
            return True
        a = self.find_item(i, kind, xref)
        return a is not None and a.type[0] not in (pymupdf.PDF_ANNOT_HIGHLIGHT, pymupdf.PDF_ANNOT_UNDERLINE,
                                                    pymupdf.PDF_ANNOT_STRIKE_OUT, pymupdf.PDF_ANNOT_SQUIGGLY,
                                                    pymupdf.PDF_ANNOT_REDACT)

    # ----------------------------------------------------------- souris
    def wheelEvent(self, e):
        if e.modifiers() & Qt.ControlModifier:
            f = 1.12 if e.angleDelta().y() > 0 else 1 / 1.12
            self.set_zoom(self.zoom * f)
            e.accept()
            return
        super().wheelEvent(e)

    def mousePressEvent(self, e):
        if not self.doc:
            return
        if e.button() == Qt.MiddleButton:
            self._pan = e.position()
            self.viewport().setCursor(Qt.ClosedHandCursor)
            return
        if e.button() != Qt.LeftButton:
            return super().mousePressEvent(e)
        if self.inline:
            if self.editor_margin_hit(e.position().toPoint()):
                self.drag = {"mode": "move_editor", "start": self.mapToScene(e.position().toPoint()),
                             "scene0": QPointF(self.inline["scene"])}
                self.viewport().setCursor(Qt.ClosedHandCursor)
                return
            self.close_inline(commit=True)
            return
        sp = self.mapToScene(e.position().toPoint())
        i = self.page_at(sp)
        tool = self.tool
        self.clear_hover()
        # bords / coins du cadre de sélection : redimensionner, quel que soit l'outil
        zone = self.handle_zone(sp)
        if zone:
            self.drag = {"mode": "resize", "start": sp, "rect": self.selection_rect(), "page": self.sel[0],
                         "zone": zone, "ratio": self.keep_ratio(zone)}
            return
        if tool != SELECT and self.sel:
            self.set_selection(None)
        if tool == SELECT:
            if i < 0:
                self.set_selection(None)
                return
            hit = self.hit_test(i, self.to_pdf(i, sp), cycle=bool(e.modifiers() & Qt.AltModifier))
            self.set_selection(hit)
            if hit:
                self.drag = {"mode": "move", "start": sp, "rect": self.selection_rect(), "page": i}
            return
        if i < 0:
            return
        if tool == FILL:
            hit = next((h for h in self.hit_candidates(i, self.to_pdf(i, sp)) if h[1] == "widget"), None)
            if hit:
                self.fill_widget(i, hit[2])
            return
        if tool == PEN:
            self.drag = {"mode": "pen", "page": i, "pts": [sp]}
            self.temp = QGraphicsPathItem()
            pen = QPen(self.win.current_qcolor(), self.win.stroke_width() * self.zoom, Qt.SolidLine,
                       Qt.RoundCap, Qt.RoundJoin)
            self.temp.setPen(pen)
            self.temp.setZValue(40)
            self.scene_.addItem(self.temp)
            return
        if tool in DRAG_RECT_TOOLS or tool in LINE_TOOLS or tool in CLICK_TOOLS:
            self.drag = {"mode": "create", "page": i, "start": sp, "cur": sp}
            if tool in LINE_TOOLS:
                self.temp = QGraphicsLineItem()
            else:
                self.temp = QGraphicsRectItem()
            pen = QPen(ACCENT, 1.5, Qt.DashLine)
            pen.setCosmetic(True)
            self.temp.setPen(pen)
            if isinstance(self.temp, QGraphicsRectItem):
                self.temp.setBrush(QColor(139, 124, 255, 30))
            self.temp.setZValue(40)
            self.temp.setVisible(False)
            self.scene_.addItem(self.temp)

    def mouseMoveEvent(self, e):
        if not self.doc:
            return super().mouseMoveEvent(e)
        if getattr(self, "_pan", None) is not None and e.buttons() & Qt.MiddleButton:
            d = e.position() - self._pan
            self._pan = e.position()
            self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - int(d.x()))
            self.verticalScrollBar().setValue(self.verticalScrollBar().value() - int(d.y()))
            return
        sp = self.mapToScene(e.position().toPoint())
        d = self.drag
        if not d and self.inline and self.inline["kind"] == "text":
            hit = self.editor_margin_hit(e.position().toPoint())
            self.viewport().setCursor(Qt.SizeAllCursor if hit else self.tool_cursor())
            return
        if d:
            if d["mode"] == "move_editor":
                st = self.inline
                if st:
                    st["scene"] = d["scene0"] + (sp - d["start"])
                    self.position_inline()
                return
            if d["mode"] == "move" and self.can_move():
                off = sp - d["start"]
                if not d.get("float") and off.manhattanLength() > 3:
                    self.clear_hover()
                    d["float"] = self.begin_float(d["page"])
                if d.get("float"):
                    self.place_float(d["rect"].translated(off))
                for it in self.sel_items:
                    it.setPos(off)
                self.viewport().setCursor(Qt.SizeAllCursor)
            elif d["mode"] == "resize":
                r = self.resize_rect(d["rect"], d["zone"], sp - d["start"], d.get("ratio"))
                if not d.get("float"):
                    d["float"] = self.begin_float(d["page"])
                if d.get("float"):
                    self.place_float(r)
                self._place_handles(r.adjusted(-3, -3, 3, 3))
            elif d["mode"] == "pen":
                sp = self.clamp_to_page(d["page"], sp)
                d["pts"].append(sp)
                path = QPainterPath(d["pts"][0])
                for p in d["pts"][1:]:
                    path.lineTo(p)
                self.temp.setPath(path)
            elif d["mode"] == "create":
                sp = self.clamp_to_page(d["page"], sp)
                d["cur"] = sp
                if isinstance(self.temp, QGraphicsLineItem):
                    self.temp.setLine(d["start"].x(), d["start"].y(), sp.x(), sp.y())
                else:
                    self.temp.setRect(QRectF(d["start"], sp).normalized())
                self.temp.setVisible((sp - d["start"]).manhattanLength() > 4)
            return
        # survol des bords du cadre de sélection
        zone = self.handle_zone(sp)
        if zone:
            self.clear_hover()
            self.viewport().setCursor(ZONE_CURSORS[zone])
            self._zone_cursor = True
            return
        if getattr(self, "_zone_cursor", False):
            self._zone_cursor = False
            self.viewport().setCursor(self.tool_cursor())
        i = self.page_at(sp)
        if self.ghost is not None:
            self.ghost.setVisible(i >= 0)
            br = self.ghost.boundingRect()
            s = self.ghost.scale()
            self.ghost.setPos(sp - QPointF(br.width() * s / 2, br.height() * s / 2))
        if i < 0:
            self.clear_hover()
            return
        pt = self.to_pdf(i, sp)
        if self.tool == EDIT_TEXT:
            hit = self.span_at(i, pt)
            if hit:
                self.show_hover_rect(self.rect_to_scene(i, hit[0]).adjusted(-1, -1, 1, 1))
            else:
                self.clear_hover()
        elif self.tool in (SELECT, FILL):
            if self.tool == FILL:
                hit = next((h for h in self.hit_candidates(i, pt) if h[1] == "widget"), None)
            else:
                hit = self.hit_test(i, pt)
            if hit:
                obj = self.find_item(*hit)
                if obj is not None and hit != self.sel:
                    self.show_hover_rect(self.rect_to_scene(i, obj.rect).adjusted(-2, -2, 2, 2),
                                         fill_alpha=18, dash=True)
                self.viewport().setCursor(Qt.PointingHandCursor if self.tool == FILL else Qt.SizeAllCursor)
            else:
                self.clear_hover()
                self.viewport().setCursor(Qt.ArrowCursor if self.tool == SELECT else Qt.PointingHandCursor)

    def mouseReleaseEvent(self, e):
        if getattr(self, "_pan", None) is not None and e.button() == Qt.MiddleButton:
            self._pan = None
            self.viewport().setCursor(self.tool_cursor())
            return
        d, self.drag = self.drag, None
        if not d or e.button() != Qt.LeftButton:
            return super().mouseReleaseEvent(e)
        sp = self.mapToScene(e.position().toPoint())
        if self.temp is not None:
            try:
                self.scene_.removeItem(self.temp)
            except RuntimeError:
                pass
            self.temp = None
        mode = d["mode"]
        if mode == "move_editor":
            st = self.inline
            if st:
                i = st["page"]
                anchor = self.clamp_to_page(i, st["scene"] + QPointF(4, 4))
                st["scene"] = anchor - QPointF(4, 4)
                st["pos"] = self.to_pdf(i, anchor)
                self.position_inline()
                st["ed"].setFocus()
            self.viewport().setCursor(Qt.SizeAllCursor)
            return
        if mode == "move":
            moved = (sp - d["start"]).manhattanLength() > 3
            if moved and self.can_move():
                self.apply_move(d["page"], sp - d["start"])
            else:
                self.update_selection_overlay()
            self.end_float(d)
            self.clear_hover()
            return
        if mode == "resize":
            r = self.resize_rect(d["rect"], d["zone"], sp - d["start"], d.get("ratio"))
            if (sp - d["start"]).manhattanLength() > 2:
                self.apply_resize(d["page"], r, d["zone"])
            else:
                self.update_selection_overlay()
            self.end_float(d)
            self.clear_hover()
            return
        if mode == "pen":
            pts = d["pts"]
            if len(pts) > 1:
                i = d["page"]
                self.win.do(lambda: self._make_ink(i, pts), [i])
            return
        if mode == "create":
            self.create_at(d["page"], d["start"], self.clamp_to_page(d["page"], sp))

    def mouseDoubleClickEvent(self, e):
        if not self.doc or self.tool != SELECT or e.button() != Qt.LeftButton:
            return super().mouseDoubleClickEvent(e)
        sp = self.mapToScene(e.position().toPoint())
        i = self.page_at(sp)
        if i < 0:
            return
        hit = self.hit_test(i, self.to_pdf(i, sp))
        if hit:
            self.set_selection(hit)
            self.edit_properties()

    def contextMenuEvent(self, e):
        if not self.doc:
            return
        sp = self.mapToScene(e.pos())
        i = self.page_at(sp)
        if i < 0:
            return
        hit = self.hit_test(i, self.to_pdf(i, sp))
        m = QMenu(self)
        if hit:
            self.set_selection(hit)
            if hit[1] == "widget":
                m.addAction("Remplir / modifier la valeur", lambda: self.fill_widget(i, hit[2]))
            m.addAction("Propriétés…", self.edit_properties)
            m.addSeparator()
            m.addAction("Supprimer", self.delete_selection)
        else:
            m.addAction("Ajouter du texte ici", lambda: self.create_at(i, sp, sp, tool=ADD_TEXT))
            m.addAction("Ajouter une note ici", lambda: self.create_at(i, sp, sp, tool=NOTE))
            m.addAction("Insérer la date ici", lambda: self.create_at(i, sp, sp, tool=DATE))
        m.exec(e.globalPos())

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Delete, Qt.Key_Backspace) and self.sel:
            self.delete_selection()
            return
        if e.key() == Qt.Key_Escape:
            self.close_inline(commit=False)
            self.win.select_tool(SELECT)
            return
        super().keyPressEvent(e)

    # ----------------------------------------------------------- créations
    def create_at(self, i, a, b, tool=None):
        tool = tool or self.tool
        win = self.win
        dragged = (b - a).manhattanLength() > 6
        pa, pb = self.to_pdf(i, a), self.to_pdf(i, b)
        rect = pymupdf.Rect(pa, pb).normalize()
        color = win.current_color()
        size = win.font_size()
        family = win.font_family()
        width = win.stroke_width()
        page = self.doc[i]
        doc = self.doc

        if tool == EDIT_TEXT:
            hit = self.span_at(i, pa)
            if not hit:
                win.toast("Cliquez directement sur un texte existant pour le modifier.")
                return
            r, s, d = hit
            bold, italic = C.span_bold_italic(s)
            has_orig = C.original_font(doc, page, s, s["text"]) is not None
            dlg = TextDialog(win, "Modifier le texte", s["text"], C.guess_family(s), round(s["size"], 1),
                             rgb_to_qcolor(C.int_to_rgb(s["color"])), multiline=False, bold=bold,
                             italic=italic, original=has_orig)
            if dlg.exec():
                v = dlg.values()
                fam = v["family"] or C.guess_family(s)
                win.do(lambda: C.replace_span(doc, page, s, d, v["text"], fam, v["size"],
                                              qcolor_to_rgb(v["color"]), v["bold"], v["italic"],
                                              v["use_original"]), [i])
            self.clear_hover()
            return

        if tool == ADD_TEXT:
            self.open_text_editor(i, pa)
            return
        if tool == DATE:
            txt = datetime.date.today().strftime(win.date_format())
            win.do(lambda: C.add_freetext(page, pa, txt, family, size, color), [i])
            return
        if tool == NOTE:
            txt, ok = QInputDialog.getMultiLineText(win, "Note", "Texte de la note :")
            if ok and txt.strip():
                def f():
                    a = page.add_text_annot(pa, txt, icon="Comment")
                    a.set_colors(stroke=(1, 0.8, 0.1))
                    a.update()
                win.do(f, [i])
            return
        if tool in (CHECK, CROSS):
            s = max(8.0, size * 1.3)
            r = rect if dragged else pymupdf.Rect(pa.x - s / 2, pa.y - s / 2, pa.x + s / 2, pa.y + s / 2)
            pts = C.ink_check(r) if tool == CHECK else C.ink_cross(r)
            w = max(1.2, r.width / 9)
            win.do(lambda: C.style_annot(page.add_ink_annot(pts), color, w), [i])
            return
        if tool in (SIGN, IMAGE):
            if not self.pending_image:
                win.request_image(tool)
                return
            png, w, h = self.pending_image
            if dragged:
                ratio = h / max(1, w)
                rw = rect.width
                rect = pymupdf.Rect(rect.x0, rect.y0, rect.x0 + rw, rect.y0 + rw * ratio)
            else:
                rw = self._default_img_width(w, h)
                rh = rw * h / max(1, w)
                rect = pymupdf.Rect(pa.x - rw / 2, pa.y - rh / 2, pa.x + rw / 2, pa.y + rh / 2)
            def f():
                a = page.add_stamp_annot(rect, stamp=png)
                a.set_info(title="Signature" if tool == SIGN else "Image")
            win.do(f, [i])
            if tool == SIGN:
                win.toast("Signature placée ✔  — outil Sélection pour la déplacer ou la redimensionner.")
            return
        if tool == F_CHECK:
            s = 14
            r = rect if dragged else pymupdf.Rect(pa.x - s / 2, pa.y - s / 2, pa.x + s / 2, pa.y + s / 2)
            name = C.unique_name(doc, "Case")
            win.do(lambda: C.add_checkbox(page, r, name, color), [i])
            return
        if tool == F_RADIO:
            s = 14
            r = rect if dragged else pymupdf.Rect(pa.x - s / 2, pa.y - s / 2, pa.x + s / 2, pa.y + s / 2)
            dlg = FieldDialog(win, "radio", self.last_radio_group, groups=C.radio_groups(doc))
            if dlg.exec():
                g = dlg.values()["name"] or "Question1"
                self.last_radio_group = g
                win.do(lambda: C.add_radio(doc, page, r, g, color), [i])
            return
        if tool in (F_TEXT, F_COMBO, F_LIST):
            if not dragged:
                wd, ht = (180, 22) if tool != F_LIST else (160, 70)
                rect = pymupdf.Rect(pa.x, pa.y, pa.x + wd, pa.y + ht)
            kind = {F_TEXT: "text", F_COMBO: "combo", F_LIST: "list"}[tool]
            prefix = {F_TEXT: "Texte", F_COMBO: "Liste", F_LIST: "Choix"}[tool]
            dlg = FieldDialog(win, kind, C.unique_name(doc, prefix))
            if dlg.exec():
                v = dlg.values()
                name = v["name"] or C.unique_name(doc, prefix)
                if name in C.all_field_names(doc):
                    name = C.unique_name(doc, name + "_")
                if tool == F_TEXT:
                    if v["multiline"] and not dragged:
                        rect.y1 = rect.y0 + 60
                    win.do(lambda: C.add_text_field(page, rect, name, v["value"], v["multiline"],
                                                    v["fontsize"], color), [i])
                else:
                    win.do(lambda: C.add_choice(page, rect, name, v["options"] or ["Option 1"],
                                                tool == F_LIST, v["fontsize"], color), [i])
            return
        if not dragged and tool not in LINE_TOOLS:
            if tool in (RECT, ELLIPSE, WHITEOUT, REDACT, HIGHLIGHT, UNDERLINE, STRIKE):
                win.toast("Cliquez-glissez pour définir la zone.")
            return
        if tool in (HIGHLIGHT, UNDERLINE, STRIKE):
            quads = [r.quad for r in C.line_rects(page, rect)] or [rect.quad]
            def f():
                if tool == HIGHLIGHT:
                    a = page.add_highlight_annot(quads=quads)
                    a.set_colors(stroke=win.highlight_color())
                elif tool == UNDERLINE:
                    a = page.add_underline_annot(quads=quads)
                    a.set_colors(stroke=color)
                else:
                    a = page.add_strikeout_annot(quads=quads)
                    a.set_colors(stroke=color)
                a.update()
            win.do(f, [i])
            return
        if tool == RECT:
            win.do(lambda: C.style_annot(page.add_rect_annot(rect), color, width, win.fill_color()), [i])
        elif tool == ELLIPSE:
            win.do(lambda: C.style_annot(page.add_circle_annot(rect), color, width, win.fill_color()), [i])
        elif tool in LINE_TOOLS:
            if (b - a).manhattanLength() < 4:
                return
            def f():
                ann = page.add_line_annot(pa, pb)
                if tool == ARROW:
                    ann.set_line_ends(pymupdf.PDF_ANNOT_LE_NONE, pymupdf.PDF_ANNOT_LE_OPEN_ARROW)
                C.style_annot(ann, color, width, color if tool == ARROW else None)
            win.do(f, [i])
        elif tool in (WHITEOUT, REDACT):
            fill = (1, 1, 1) if tool == WHITEOUT else (0, 0, 0)
            def f():
                page.add_redact_annot(rect, fill=fill)
                page.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_PIXELS,
                                      graphics=pymupdf.PDF_REDACT_LINE_ART_REMOVE_IF_TOUCHED
                                      if hasattr(pymupdf, "PDF_REDACT_LINE_ART_REMOVE_IF_TOUCHED") else 1)
            win.do(f, [i])

    def _make_ink(self, i, scene_pts):
        pts = [tuple(self.to_pdf(i, p)) for p in scene_pts]
        # simplification légère
        simp = [pts[0]]
        for p in pts[1:]:
            if abs(p[0] - simp[-1][0]) + abs(p[1] - simp[-1][1]) > 0.6:
                simp.append(p)
        if len(simp) < 2:
            simp.append((simp[0][0] + 0.5, simp[0][1] + 0.5))
        C.style_annot(self.doc[i].add_ink_annot([simp]), self.win.current_color(), self.win.stroke_width())

    # ----------------------------------------------------------- déplacer/redimensionner
    def apply_move(self, i, off):
        _, kind, xref = self.sel
        old = self.selection_rect()
        new_scene = old.translated(off)
        new = self.rect_to_pdf(i, new_scene)
        d = self.to_pdf(i, QPointF(off.x(), off.y()) + self.to_scene(i, (0, 0))) - pymupdf.Point(0, 0)
        doc = self.doc
        page = doc[i]

        def f():
            if kind == "widget":
                w = self.find_item(i, kind, xref)
                C.set_widget_pdf_rect(page, xref, new)
                return
            a = self.find_item(i, kind, xref)
            t = a.type[0]
            if t in (pymupdf.PDF_ANNOT_LINE, pymupdf.PDF_ANNOT_INK, pymupdf.PDF_ANNOT_POLYGON,
                     pymupdf.PDF_ANNOT_POLY_LINE):
                self._rebuild_vector(page, a, lambda p: (p[0] + d.x, p[1] + d.y))
            else:
                a.set_rect(new)
        self.win.do(f, [i], keep_selection=True)

    def apply_resize(self, i, qr, zone="br"):
        _, kind, xref = self.sel
        new = self.rect_to_pdf(i, qr)
        page = self.doc[i]

        def f():
            if kind == "widget":
                w = self.find_item(i, kind, xref)
                if w.field_type == pymupdf.PDF_WIDGET_TYPE_RADIOBUTTON:
                    C.set_widget_pdf_rect(page, xref, new)
                else:
                    w.rect = new
                    w.update()
                return
            a = self.find_item(i, kind, xref)
            if a.type[0] == pymupdf.PDF_ANNOT_INK:
                o = a.rect
                pts = [p for stroke in a.vertices for p in stroke]
                inner = pymupdf.Rect(min(p[0] for p in pts), min(p[1] for p in pts),
                                     max(p[0] for p in pts), max(p[1] for p in pts))
                # marge = épaisseur du trait autour des points
                ml, mt, mr, mb = inner.x0 - o.x0, inner.y0 - o.y0, o.x1 - inner.x1, o.y1 - inner.y1
                tgt = pymupdf.Rect(new.x0 + ml, new.y0 + mt, max(new.x0 + ml + 1, new.x1 - mr),
                                   max(new.y0 + mt + 1, new.y1 - mb))
                sx = tgt.width / max(0.1, inner.width)
                sy = tgt.height / max(0.1, inner.height)
                self._rebuild_vector(page, a, lambda p: (tgt.x0 + (p[0] - inner.x0) * sx,
                                                         tgt.y0 + (p[1] - inner.y0) * sy))
            elif a.type[0] == pymupdf.PDF_ANNOT_STAMP:
                a.set_rect(new)
            elif a.type[0] == pymupdf.PDF_ANNOT_FREE_TEXT:
                # agrandir / réduire un texte = changer sa taille de police
                o = a.rect
                fam, size, color = C.freetext_props(a)
                text = a.info.get("content", "")
                scale = new.height / max(0.1, o.height)
                page.delete_annot(a)
                na = C.add_freetext(page, new.tl, text, fam, max(4.0, round(size * scale, 1)), color)
                self.sel = (i, "annot", na.xref)
            else:
                a.set_rect(new)
        self.win.do(f, [i], keep_selection=True)

    def _rebuild_vector(self, page, a, fn):
        t = a.type[0]
        colors, border, opacity = a.colors, a.border, a.opacity
        verts = a.vertices
        if t == pymupdf.PDF_ANNOT_INK:
            new = page.add_ink_annot([[fn(p) for p in stroke] for stroke in verts])
        elif t == pymupdf.PDF_ANNOT_LINE:
            new = page.add_line_annot(fn(verts[0]), fn(verts[1]))
            le = a.line_ends
            if le:
                new.set_line_ends(*le)
        elif t == pymupdf.PDF_ANNOT_POLYGON:
            new = page.add_polygon_annot([fn(p) for p in verts])
        else:
            new = page.add_polyline_annot([fn(p) for p in verts])
        new.set_colors(stroke=colors.get("stroke"), fill=colors.get("fill"))
        if border and border.get("width") is not None:
            new.set_border(width=border["width"])
        if opacity is not None and opacity >= 0:
            new.set_opacity(opacity)
        new.update()
        page.delete_annot(a)
        self.sel = (self.sel[0], "annot", new.xref)

    def delete_selection(self):
        if not self.sel:
            return
        i, kind, xref = self.sel
        page = self.doc[i]

        def f():
            obj = self.find_item(i, kind, xref)
            if obj is None:
                return
            if kind == "widget":
                page.delete_widget(obj)
            else:
                page.delete_annot(obj)
        self.sel = None
        self.win.do(f, [i])
        self.win.selection_changed(None)

    # ----------------------------------------------------------- propriétés / remplissage
    def edit_properties(self):
        if not self.sel:
            return
        i, kind, xref = self.sel
        page = self.doc[i]
        obj = self.find_item(i, kind, xref)
        win = self.win
        if obj is None:
            return
        if kind == "widget":
            ft = obj.field_type
            kindmap = {pymupdf.PDF_WIDGET_TYPE_TEXT: "text", pymupdf.PDF_WIDGET_TYPE_COMBOBOX: "combo",
                       pymupdf.PDF_WIDGET_TYPE_LISTBOX: "list", pymupdf.PDF_WIDGET_TYPE_RADIOBUTTON: "radio",
                       pymupdf.PDF_WIDGET_TYPE_CHECKBOX: "check"}
            k = kindmap.get(ft)
            if not k:
                return self.fill_widget(i, xref)
            dlg = FieldDialog(win, k, obj.field_name or "", obj.field_value if k == "text" else "",
                              C.choice_labels(obj), bool(obj.field_flags & pymupdf.PDF_TX_FIELD_IS_MULTILINE),
                              obj.text_fontsize or 0, editing=True)
            if dlg.exec():
                v = dlg.values()

                def f():
                    w = self.find_item(i, kind, xref)
                    if k == "radio":
                        return
                    if v["name"] and v["name"] != w.field_name:
                        w.field_name = v["name"]
                    if k == "text":
                        w.field_value = v["value"]
                        if v["multiline"]:
                            w.field_flags |= pymupdf.PDF_TX_FIELD_IS_MULTILINE
                        else:
                            w.field_flags &= ~pymupdf.PDF_TX_FIELD_IS_MULTILINE
                    if k in ("combo", "list") and v["options"]:
                        w.choice_values = v["options"]
                        if w.field_value not in v["options"]:
                            w.field_value = v["options"][0]
                    if k in ("text", "combo", "list"):
                        w.text_fontsize = v["fontsize"]
                    w.update()
                win.do(f, [i], keep_selection=True)
            return
        t = obj.type[0]
        if t == pymupdf.PDF_ANNOT_FREE_TEXT and obj.rect.width > 0:
            fam, size, color = C.freetext_props(obj)
            self.win.set_style_values(fam, size, rgb_to_qcolor(color))
            self.open_text_editor(i, obj.rect.tl, obj.info.get("content", ""), xref)
            return
        if t == pymupdf.PDF_ANNOT_FREE_TEXT:
            fam, size, color = C.freetext_props(obj)
            dlg = TextDialog(win, "Modifier le texte", obj.info.get("content", ""), fam, size, rgb_to_qcolor(color))
            if dlg.exec():
                v = dlg.values()
                pos = obj.rect.tl

                def f():
                    a = self.find_item(i, kind, xref)
                    page.delete_annot(a)
                    if v["text"].strip():
                        na = C.add_freetext(page, pos, v["text"], v["family"], v["size"], qcolor_to_rgb(v["color"]))
                        self.sel = (i, "annot", na.xref)
                win.do(f, [i], keep_selection=True)
        elif t == pymupdf.PDF_ANNOT_TEXT:
            txt, ok = QInputDialog.getMultiLineText(win, "Note", "Texte de la note :", obj.info.get("content", ""))
            if ok:
                def f():
                    a = self.find_item(i, kind, xref)
                    a.set_info(content=txt)
                    a.update()
                win.do(f, [i], keep_selection=True)
        elif t in (pymupdf.PDF_ANNOT_SQUARE, pymupdf.PDF_ANNOT_CIRCLE, pymupdf.PDF_ANNOT_LINE,
                   pymupdf.PDF_ANNOT_INK, pymupdf.PDF_ANNOT_HIGHLIGHT, pymupdf.PDF_ANNOT_UNDERLINE,
                   pymupdf.PDF_ANNOT_STRIKE_OUT):
            m = QMenu(self)
            m.addAction("Appliquer la couleur et l'épaisseur actuelles", lambda: self.restyle(i, xref))
            m.addAction("Supprimer", self.delete_selection)
            m.exec(QCursor.pos())

    def restyle(self, i, xref):
        def f():
            a = self.find_item(i, "annot", xref)
            t = a.type[0]
            fill = None
            if t in (pymupdf.PDF_ANNOT_SQUARE, pymupdf.PDF_ANNOT_CIRCLE):
                fill = self.win.fill_color() or []
            a.set_colors(stroke=self.win.current_color(), fill=fill) if fill is not None else \
                a.set_colors(stroke=self.win.current_color())
            if t not in (pymupdf.PDF_ANNOT_HIGHLIGHT, pymupdf.PDF_ANNOT_UNDERLINE, pymupdf.PDF_ANNOT_STRIKE_OUT):
                a.set_border(width=self.win.stroke_width())
            a.update()
        self.win.do(f, [i], keep_selection=True)

    def fill_widget(self, i, xref):
        w = self.find_item(i, "widget", xref)
        if w is None:
            return
        doc = self.doc
        ft = w.field_type
        if ft == pymupdf.PDF_WIDGET_TYPE_CHECKBOX:
            self.win.do(lambda: C.toggle_checkbox(doc, self.find_item(i, "widget", xref)), [i])
        elif ft == pymupdf.PDF_WIDGET_TYPE_RADIOBUTTON:
            self.win.do(lambda: C.select_radio(doc, xref), None)
        elif ft == pymupdf.PDF_WIDGET_TYPE_TEXT:
            if w.field_flags & pymupdf.PDF_TX_FIELD_IS_MULTILINE:
                txt, ok = QInputDialog.getMultiLineText(self.win, w.field_name or "Champ", "Valeur :",
                                                        w.field_value or "")
                if ok:
                    self._set_value(i, xref, txt)
            else:
                self.open_inline(i, w)
        elif ft in (pymupdf.PDF_WIDGET_TYPE_COMBOBOX, pymupdf.PDF_WIDGET_TYPE_LISTBOX):
            labels = C.choice_labels(w)
            exports = C.choice_exports(w)
            if not labels:
                return
            cur = w.field_value if isinstance(w.field_value, str) else ""
            idx = exports.index(cur) if cur in exports else 0
            choice, ok = QInputDialog.getItem(self.win, w.field_name or "Choix", "Choisissez :", labels, idx, False)
            if ok and choice in labels:
                self._set_value(i, xref, exports[labels.index(choice)])

    def _set_value(self, i, xref, value):
        def f():
            w = self.find_item(i, "widget", xref)
            w.field_value = value
            w.update()
        self.win.do(f, [i])

    def open_inline(self, i, w):
        qr = self.rect_to_scene(i, w.rect)
        vr = self.mapFromScene(qr).boundingRect()
        ed = QLineEdit(self.viewport())
        ed.setObjectName("inlineEdit")
        ed.setText(w.field_value or "")
        ed.setGeometry(vr.adjusted(-2, -2, 2, 2))
        px = int(max(10, min((w.text_fontsize or 11) * self.zoom, vr.height() * 0.75)))
        ed.setStyleSheet(f"QLineEdit#inlineEdit {{ font-family: 'Arial'; font-size: {px}px; }}")
        ed.show()
        ed.setFocus()
        ed.selectAll()
        self.inline = {"kind": "field", "ed": ed, "page": i, "xref": w.xref, "scene": qr.topLeft() - QPointF(2, 2)}
        ed.returnPressed.connect(lambda: self.close_inline(True))

    # ---- saisie de texte directement sur la page
    def open_text_editor(self, i, pa, text="", xref=None):
        self.close_inline(True)
        ed = InlineTextEdit(self)
        ed.setPlainText(text)
        scene = self.to_scene(i, pa) - QPointF(4, 4)
        self.inline = {"kind": "text", "ed": ed, "page": i, "pos": pymupdf.Point(pa), "xref": xref,
                       "scene": scene, "orig": text}
        self.update_inline_style()
        if xref is not None:  # masque l'ancien texte pendant l'édition
            self.render_hidden(i, "annot", xref)
        self.position_inline()
        ed.show()
        ed.setFocus()
        ed.moveCursor(ed.textCursor().MoveOperation.End)
        self.win.toast("Tapez votre texte · Ctrl+Entrée ou clic ailleurs pour valider · Échap pour annuler", 6000)

    EDITOR_MARGIN = 25

    def editor_margin_hit(self, vpos):
        """Vrai si le point (viewport) est dans la bande de 25 px autour de la zone de texte."""
        st = self.inline
        if not st or st["kind"] != "text":
            return False
        g = st["ed"].geometry()
        m = self.EDITOR_MARGIN
        return g.adjusted(-m, -m, m, m).contains(vpos) and not g.contains(vpos)

    def update_inline_style(self):
        st = self.inline
        if st and st["kind"] == "text":
            st["ed"].apply_style(self.win.font_family(), self.win.font_size(), self.win.current_qcolor(), self.zoom)

    def position_inline(self):
        st = self.inline
        if st:
            st["ed"].move(self.mapFromScene(st["scene"]))

    def close_inline(self, commit=True):
        st = self.inline
        if not st:
            return
        self.inline = None
        ed = st["ed"]
        ed.hide()
        ed.deleteLater()
        if not self.doc:
            return
        i = st["page"]
        if st["kind"] == "field":
            txt = ed.text()
            if commit:
                w = self.find_item(i, "widget", st["xref"])
                if w is not None and (w.field_value or "") != txt:
                    self._set_value(i, st["xref"], txt)
            return
        txt = ed.toPlainText()
        xref = st["xref"]
        if not commit or (xref is None and not txt.strip()):
            if xref is not None:
                self.refresh_pages([i])  # réaffiche le texte d'origine
            return
        page = self.doc[i]
        pos = st["pos"]
        fam, size, color = self.win.font_family(), self.win.font_size(), self.win.current_color()

        def f():
            if xref is not None:
                old = self.find_item(i, "annot", xref)
                if old is not None:
                    page.delete_annot(old)
            if txt.strip():
                na = C.add_freetext(page, pos, txt, fam, size, color)
                if xref is not None:
                    self.sel = (i, "annot", na.xref)
        self.win.do(f, [i], keep_selection=xref is not None)

    # ---- aperçu flottant pendant un déplacement / redimensionnement
    def keep_ratio(self, zone):
        """Proportions conservées pour signatures/images et textes."""
        if not self.sel or self.sel[1] != "annot":
            return None
        a = self.find_item(*self.sel)
        if a is not None and a.type[0] in (pymupdf.PDF_ANNOT_STAMP, pymupdf.PDF_ANNOT_FREE_TEXT) \
                and a.rect.width > 0:
            return a.rect.height / a.rect.width
        return None

    def stamp_ratio(self):
        if not self.sel or self.sel[1] != "annot":
            return None
        a = self.find_item(*self.sel)
        if a is not None and a.type[0] == pymupdf.PDF_ANNOT_STAMP and a.rect.width > 0:
            return a.rect.height / a.rect.width
        return None

    def _annot_of(self, obj, kind):
        return obj._annot if kind == "widget" else obj

    def render_hidden(self, i, kind, xref):
        """Re-rend la page sans l'objet indiqué (masqué temporairement)."""
        obj = self.find_item(i, kind, xref)
        if obj is None:
            return
        a = self._annot_of(obj, kind)
        fl = a.flags
        try:
            a.set_flags(fl | pymupdf.PDF_ANNOT_IS_HIDDEN)
            self._render_page(i, self.devicePixelRatioF())
        finally:
            a.set_flags(fl)

    def begin_float(self, i):
        if not self.sel:
            return None
        _, kind, xref = self.sel
        obj = self.find_item(i, kind, xref)
        rect = self.selection_rect()
        if obj is None or rect is None or rect.width() < 1 or rect.height() < 1:
            return None
        dpr = self.devicePixelRatioF()
        page = self.doc[i]
        try:
            if page.rotation == 0:
                a = self._annot_of(obj, kind)
                pix = a.get_pixmap(matrix=pymupdf.Matrix(self.zoom * dpr, self.zoom * dpr), alpha=True)
                fmt = QImage.Format_RGBA8888 if pix.alpha else QImage.Format_RGB888
                img = QImage(pix.samples, pix.width, pix.height, pix.stride, fmt).copy()
                qp = QPixmap.fromImage(img)
            else:
                cur = self.pages[i]["pix"].pixmap()
                src = rect.translated(-self.pages[i]["pos"])
                qp = cur.copy(int(src.x() * dpr), int(src.y() * dpr), int(src.width() * dpr), int(src.height() * dpr))
            self.render_hidden(i, kind, xref)
        except Exception:
            return None
        it = QGraphicsPixmapItem(qp)
        it.setTransformationMode(Qt.SmoothTransformation)
        it.setZValue(35)
        it.setOpacity(0.92)
        self.scene_.addItem(it)
        self.float_item = it
        self.place_float(rect)
        return it

    def place_float(self, r):
        it = getattr(self, "float_item", None)
        if it is None:
            return
        pm = it.pixmap()
        if pm.isNull():
            return
        it.setTransform(QTransform.fromScale(r.width() / max(1, pm.width()), r.height() / max(1, pm.height())))
        it.setPos(r.topLeft())

    def end_float(self, d):
        it = getattr(self, "float_item", None)
        self.float_item = None
        if it is not None:
            try:
                self.scene_.removeItem(it)
            except RuntimeError:
                pass
        if d.get("float"):
            p = d["page"]
            if p < len(self.pages):
                self.pages[p]["z"] = None
            self.render_visible()
