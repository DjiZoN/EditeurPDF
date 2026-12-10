"""Opérations PDF (sans interface) basées sur PyMuPDF."""
import os
import re
import uuid

import pymupdf

WIN_FONTS = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")

# famille -> (normal, gras, italique, gras-italique) : fichiers Windows, puis police Base14 de secours
FONT_FILES = {
    "Helvetica / Arial": (("arial.ttf", "arialbd.ttf", "ariali.ttf", "arialbi.ttf"),
                          ("helv", "hebo", "heit", "hebi")),
    "Times New Roman": (("times.ttf", "timesbd.ttf", "timesi.ttf", "timesbi.ttf"),
                        ("tiro", "tibo", "tiit", "tibi")),
    "Courier New": (("cour.ttf", "courbd.ttf", "couri.ttf", "courbi.ttf"),
                    ("cour", "cobo", "coit", "cobi")),
}
FAMILIES = list(FONT_FILES.keys())
# polices autorisées dans les annotations FreeText
FREETEXT_FONT = {"Helvetica / Arial": "helv", "Times New Roman": "tiro", "Courier New": "cour"}

WIDGET_NAMES = {
    pymupdf.PDF_WIDGET_TYPE_TEXT: "Champ texte",
    pymupdf.PDF_WIDGET_TYPE_CHECKBOX: "Case à cocher",
    pymupdf.PDF_WIDGET_TYPE_RADIOBUTTON: "Bouton radio",
    pymupdf.PDF_WIDGET_TYPE_COMBOBOX: "Liste déroulante",
    pymupdf.PDF_WIDGET_TYPE_LISTBOX: "Liste de choix",
    pymupdf.PDF_WIDGET_TYPE_BUTTON: "Bouton",
    pymupdf.PDF_WIDGET_TYPE_SIGNATURE: "Signature",
}


def style_index(bold, italic):
    return (1 if bold else 0) + (2 if italic else 0)


def font_for(family, bold=False, italic=False):
    """Retourne (fontname, fontfile|None) utilisable par insert_text."""
    files, base = FONT_FILES.get(family, FONT_FILES[FAMILIES[0]])
    idx = style_index(bold, italic)
    path = os.path.join(WIN_FONTS, files[idx])
    if os.path.exists(path):
        return "F_" + os.path.splitext(files[idx])[0], path
    return base[idx], None


def guess_family(span):
    name = span.get("font", "").lower()
    flags = span.get("flags", 0)
    if flags & 8 or "courier" in name or "mono" in name or "consol" in name:
        return "Courier New"
    if flags & 4 or "times" in name or "serif" in name and "sans" not in name or "georgia" in name \
            or "garamond" in name or "cambria" in name:
        return "Times New Roman"
    return "Helvetica / Arial"


def span_bold_italic(span):
    name = span.get("font", "").lower()
    flags = span.get("flags", 0)
    bold = bool(flags & 16) or "bold" in name or "black" in name or "heavy" in name
    italic = bool(flags & 2) or "italic" in name or "oblique" in name
    return bold, italic


def int_to_rgb(c):
    return ((c >> 16) & 255) / 255.0, ((c >> 8) & 255) / 255.0, (c & 255) / 255.0


def _font_key(name):
    """'ABCDEF+Arial-BoldMT' et 'Arial Bold' -> 'arialbold' (pour comparer les noms de police)."""
    n = re.sub(r"[^a-z0-9]", "", name.split("+")[-1].lower())
    for suffix in ("regular", "mt", "ps"):
        if n.endswith(suffix) and len(n) > len(suffix):
            n = n[: -len(suffix)]
    return n


def original_font(doc, page, span, text):
    """Essaie de réutiliser la police intégrée du span si elle contient tous les caractères."""
    want = _font_key(span.get("font", ""))
    try:
        for f in page.get_fonts(full=True):
            xref, ext, basefont = f[0], f[1], f[3]
            if _font_key(basefont) != want or ext in ("n/a", "", None):
                continue
            name, ext2, _t, buf = doc.extract_font(xref)
            if not buf or ext2 not in ("ttf", "otf", "cff", "pfa", "pfb"):
                continue
            font = pymupdf.Font(fontbuffer=buf)
            if all(ch.isspace() or font.has_glyph(ord(ch)) for ch in text):
                return "Orig%d" % xref, buf
    except Exception:
        pass
    return None


def page_spans(page):
    """Liste de (Rect, span, dir) pour l'outil « Modifier texte »."""
    out = []
    d = page.get_text("dict", flags=pymupdf.TEXT_PRESERVE_WHITESPACE)
    for b in d.get("blocks", []):
        if b.get("type") != 0:
            continue
        for line in b["lines"]:
            for s in line["spans"]:
                if s["text"].strip():
                    out.append((pymupdf.Rect(s["bbox"]), s, line.get("dir", (1, 0))))
    return out


def replace_span(doc, page, span, direction, new_text, family, size, color, bold, italic, use_original):
    """Efface le span d'origine et réécrit le nouveau texte au même endroit."""
    r = pymupdf.Rect(span["bbox"])
    horizontal = abs(direction[1]) < 0.01
    if horizontal:
        iy = r.height * 0.22
        red = pymupdf.Rect(r.x0 + 0.2, r.y0 + iy, r.x1 - 0.2, r.y1 - iy)
    else:
        ix = r.width * 0.22
        red = pymupdf.Rect(r.x0 + ix, r.y0 + 0.2, r.x1 - ix, r.y1 - 0.2)
    page.add_redact_annot(red, fill=False)
    page.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_NONE,
                          graphics=pymupdf.PDF_REDACT_LINE_ART_NONE,
                          text=pymupdf.PDF_REDACT_TEXT_REMOVE)
    if not new_text:
        return
    import math
    rot = int(round(math.degrees(math.atan2(-direction[1], direction[0])) / 90.0)) * 90 % 360
    origin = pymupdf.Point(span["origin"])
    kw = dict(fontsize=size, color=color, rotate=rot)
    orig = original_font(doc, page, span, new_text) if use_original else None
    if orig:
        try:
            # insert_text n'accepte pas de buffer : on enregistre d'abord la police dans la page
            page.insert_font(fontname=orig[0], fontbuffer=orig[1])
            page.insert_text(origin, new_text, fontname=orig[0], **kw)
            return
        except Exception:
            pass  # police d'origine inutilisable : on prend la police Windows équivalente
    fname, ffile = font_for(family, bold, italic)
    page.insert_text(origin, new_text, fontname=fname, fontfile=ffile, **kw)


_MEASURE = {}


def _measure_font(fontname):
    """Police TrueType équivalente pour mesurer correctement les caractères Unicode (œ, €, ’...)."""
    if fontname not in _MEASURE:
        fam = {"helv": "Helvetica / Arial", "tiro": "Times New Roman", "cour": "Courier New"}.get(fontname)
        f = None
        if fam:
            _n, path = font_for(fam)
            if path:
                f = pymupdf.Font(fontfile=path)
        _MEASURE[fontname] = f or pymupdf.Font(fontname)
    return _MEASURE[fontname]


def text_box_size(text, fontname, fontsize):
    lines = text.split("\n") or [""]
    font = _measure_font(fontname)
    w = max(font.text_length(l, fontsize=fontsize) for l in lines) * 1.04
    h = len(lines) * fontsize * 1.2
    return w + fontsize * 1.2 + 6, h + fontsize * 0.2 + 4


def add_freetext(page, point, text, family, size, color):
    fn = FREETEXT_FONT.get(family, "helv")
    w, h = text_box_size(text, fn, size)
    r = pymupdf.Rect(point.x, point.y, point.x + w, point.y + h)
    a = page.add_freetext_annot(r, text, fontsize=size, fontname=fn, text_color=color,
                                rotate=page.rotation)
    a.update()
    return a


def freetext_props(annot):
    """Lit police/taille/couleur d'une annotation FreeText via sa chaîne DA."""
    doc = annot.parent.parent
    t, da = doc.xref_get_key(annot.xref, "DA")
    size, fn, color = 12, "helv", (0, 0, 0)
    m = re.search(r"/(\w+)\s+([\d.]+)\s+Tf", da or "")
    if m:
        fn = m.group(1).lower()
        size = float(m.group(2)) or 12
    m = re.search(r"([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+rg", da or "")
    if m:
        color = tuple(float(x) for x in m.groups())
    else:
        m = re.search(r"([\d.]+)\s+g\b", da or "")
        if m:
            g = float(m.group(1))
            color = (g, g, g)
    fam = {"helv": "Helvetica / Arial", "tiro": "Times New Roman", "cour": "Courier New",
           "heit": "Helvetica / Arial", "tibo": "Times New Roman"}.get(fn[:4], "Helvetica / Arial")
    return fam, size, color


def ink_check(rect):
    x0, y0, w, h = rect.x0, rect.y0, rect.width, rect.height
    return [[(x0 + 0.08 * w, y0 + 0.55 * h), (x0 + 0.38 * w, y0 + 0.88 * h), (x0 + 0.95 * w, y0 + 0.1 * h)]]


def ink_cross(rect):
    x0, y0, x1, y1 = rect.x0, rect.y0, rect.x1, rect.y1
    m = rect.width * 0.12
    return [[(x0 + m, y0 + m), (x1 - m, y1 - m)], [(x1 - m, y0 + m), (x0 + m, y1 - m)]]


def style_annot(a, color, width=None, fill=None, opacity=None):
    kw = {"stroke": color}
    if fill is not None:
        kw["fill"] = fill
    a.set_colors(**kw)
    if width is not None:
        a.set_border(width=width)
    if opacity is not None:
        a.set_opacity(opacity)
    a.update()
    return a


# ---------------------------------------------------------------- formulaires
def all_field_names(doc):
    names = set()
    for p in doc:
        for w in p.widgets():
            if w.field_name:
                names.add(w.field_name)
    return names


def unique_name(doc, prefix):
    names = all_field_names(doc)
    i = 1
    while f"{prefix}{i}" in names:
        i += 1
    return f"{prefix}{i}"


def _base_widget(ftype, rect, name, color, fontsize):
    w = pymupdf.Widget()
    w.field_type = ftype
    w.field_name = name
    w.rect = rect
    w.border_color = (0.45, 0.45, 0.55)
    w.border_width = 1
    w.fill_color = (0.94, 0.95, 1.0)
    w.text_color = color
    w.text_fontsize = fontsize
    w.text_font = "Helv"
    return w


def add_text_field(page, rect, name, value="", multiline=False, fontsize=0, color=(0, 0, 0)):
    w = _base_widget(pymupdf.PDF_WIDGET_TYPE_TEXT, rect, name, color, fontsize)
    w.field_value = value or ""
    if multiline:
        w.field_flags |= pymupdf.PDF_TX_FIELD_IS_MULTILINE
    page.add_widget(w)


def add_checkbox(page, rect, name, color=(0, 0, 0)):
    w = _base_widget(pymupdf.PDF_WIDGET_TYPE_CHECKBOX, rect, name, color, 0)
    w.field_value = False
    page.add_widget(w)


def add_choice(page, rect, name, options, listbox=False, fontsize=0, color=(0, 0, 0)):
    t = pymupdf.PDF_WIDGET_TYPE_LISTBOX if listbox else pymupdf.PDF_WIDGET_TYPE_COMBOBOX
    w = _base_widget(t, rect, name, color, fontsize)
    w.choice_values = options
    w.field_value = options[0] if options else ""
    page.add_widget(w)


def _refs(s):
    return [int(x) for x in re.findall(r"(\d+)\s+0\s+R", s or "")]


def _pdf_str(s):
    return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _fields(doc):
    root = doc.pdf_catalog()
    t, v = doc.xref_get_key(root, "AcroForm/Fields")
    return root, _refs(v) if t == "array" else []


def _set_fields(doc, refs):
    root = doc.pdf_catalog()
    doc.xref_set_key(root, "AcroForm/Fields", "[" + " ".join(f"{r} 0 R" for r in refs) + "]")


def find_radio_parent(doc, group):
    _, refs = _fields(doc)
    for x in refs:
        try:
            t, name = doc.xref_get_key(x, "T")
            tk, _k = doc.xref_get_key(x, "Kids")
            if t == "string" and name == group and tk == "array":
                return x
        except Exception:
            pass
    return None


def ap_states(doc, xref, key="AP/N"):
    t, v = doc.xref_get_key(xref, key)
    if t == "dict":
        return dict((n, int(r)) for n, r in re.findall(r"/([^\s/<>\[\]()]+)\s*(\d+)\s+0\s+R", v))
    return {}


def add_radio(doc, page, rect, group, color=(0, 0, 0)):
    """Ajoute un bouton radio dans un vrai groupe (parent + enfants aux états distincts)."""
    tmp = "__radio_" + uuid.uuid4().hex[:10]
    w = _base_widget(pymupdf.PDF_WIDGET_TYPE_RADIOBUTTON, rect, tmp, color, 0)
    w.field_value = False
    page.add_widget(w)
    kid = next(x.xref for x in page.widgets() if x.field_name == tmp)
    parent = find_radio_parent(doc, group)
    n = 1
    if parent:
        n = len(_refs(doc.xref_get_key(parent, "Kids")[1])) + 1
    state = f"Choix{n}"
    for key in ("AP/N", "AP/D"):
        st = ap_states(doc, kid, key)
        if st:
            on = [v for k, v in st.items() if k != "Off"]
            parts = [f"/Off {st['Off']} 0 R"] if "Off" in st else []
            if on:
                parts.append(f"/{state} {on[0]} 0 R")
            doc.xref_set_key(kid, key, "<<" + " ".join(parts) + ">>")
    doc.xref_set_key(kid, "AS", "/Off")
    for k in ("T", "FT", "Ff", "V"):
        doc.xref_set_key(kid, k, "null")
    _, fields = _fields(doc)
    fields = [f for f in fields if f != kid]
    if parent is None:
        parent = doc.get_new_xref()
        doc.update_object(parent, f"<</FT/Btn/Ff 49152/T({_pdf_str(group)})/V/Off/Kids[{kid} 0 R]>>")
        fields.append(parent)
    else:
        kids = _refs(doc.xref_get_key(parent, "Kids")[1]) + [kid]
        doc.xref_set_key(parent, "Kids", "[" + " ".join(f"{k} 0 R" for k in kids) + "]")
    _set_fields(doc, fields)
    doc.xref_set_key(kid, "Parent", f"{parent} 0 R")
    return group


def radio_groups(doc):
    out = []
    _, refs = _fields(doc)
    for x in refs:
        try:
            t, ff = doc.xref_get_key(x, "Ff")
            tn, name = doc.xref_get_key(x, "T")
            if tn == "string" and ff.isdigit() and int(ff) & 32768:
                out.append(name)
        except Exception:
            pass
    return out


def is_checked(doc, xref):
    t, v = doc.xref_get_key(xref, "AS")
    return t == "name" and v not in ("/Off", "Off")


def select_radio(doc, kid):
    """Coche le bouton radio `kid` et décoche les autres du même groupe."""
    on = [k for k in ap_states(doc, kid) if k != "Off"]
    state = on[0] if on else "Yes"
    t, par = doc.xref_get_key(kid, "Parent")
    if t == "xref":
        parent = _refs(par)[0]
        for k in _refs(doc.xref_get_key(parent, "Kids")[1]):
            ks = [s for s in ap_states(doc, k) if s != "Off"]
            doc.xref_set_key(k, "AS", f"/{state}" if k == kid else "/Off")
        doc.xref_set_key(parent, "V", f"/{state}")
    else:
        tn, name = doc.xref_get_key(kid, "T")
        for p in doc:
            for w in p.widgets():
                if w.field_name == name and w.field_type == pymupdf.PDF_WIDGET_TYPE_RADIOBUTTON:
                    doc.xref_set_key(w.xref, "AS", f"/{state}" if w.xref == kid else "/Off")
                    doc.xref_set_key(w.xref, "V", f"/{state}")


def toggle_checkbox(doc, w):
    on = [k for k in ap_states(doc, w.xref) if k != "Off"]
    state = on[0] if on else "Yes"
    if is_checked(doc, w.xref):
        doc.xref_set_key(w.xref, "AS", "/Off")
        doc.xref_set_key(w.xref, "V", "/Off")
    else:
        doc.xref_set_key(w.xref, "AS", f"/{state}")
        doc.xref_set_key(w.xref, "V", f"/{state}")


def set_widget_pdf_rect(page, xref, rect):
    r = (rect * page.transformation_matrix).normalize()
    page.parent.xref_set_key(xref, "Rect", f"[{r.x0:g} {r.y0:g} {r.x1:g} {r.y1:g}]")


def choice_labels(w):
    out = []
    for v in (w.choice_values or []):
        out.append(v[1] if isinstance(v, (list, tuple)) and len(v) > 1 else (v[0] if isinstance(v, (list, tuple)) else v))
    return out


def choice_exports(w):
    out = []
    for v in (w.choice_values or []):
        out.append(v[0] if isinstance(v, (list, tuple)) else v)
    return out


def line_rects(page, rect):
    """Rectangles (un par ligne de texte) des mots touchés par `rect`."""
    groups = {}
    for w in page.get_text("words"):
        r = pymupdf.Rect(w[:4])
        if r.intersects(rect):
            key = (w[5], w[6])
            groups[key] = groups[key] | r if key in groups else r
    return list(groups.values())
