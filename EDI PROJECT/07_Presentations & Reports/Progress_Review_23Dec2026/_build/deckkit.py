"""Tiny slide engine: one spec -> editable .pptx (python-pptx) + matching PNG renders + PDF.

Why: this laptop has no PowerPoint or LibreOffice, so the deck is rendered by our own code with the
same Windows fonts (Bahnschrift, Segoe UI, Consolas). Every element is native in the .pptx
(text boxes, rectangles, lines with arrowheads, pictures) so the team can edit it in PowerPoint.
Units: inches on a 13.333 x 7.5 in (16:9) slide.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field
from pathlib import Path

from lxml import etree
from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

SW, SH = 13.333, 7.5
FONTS = {   # role -> (PowerPoint family, ttf, variation)
    "head": ("Bahnschrift SemiBold", "bahnschrift.ttf", b"SemiBold"),
    "label": ("Bahnschrift", "bahnschrift.ttf", b"Regular"),
    "cond": ("Bahnschrift SemiCondensed", "bahnschrift.ttf", b"SemiCondensed"),
    "body": ("Segoe UI", "segoeui.ttf", None),
    "bodyb": ("Segoe UI", "segoeuib.ttf", None),
    "mono": ("Consolas", "consola.ttf", None),
    "monob": ("Consolas", "consolab.ttf", None),
}
_font_cache: dict = {}


def hexrgb(h: str):
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def pil_font(role: str, bold: bool, px: int):
    if bold and role == "body":
        role = "bodyb"
    if bold and role == "mono":
        role = "monob"
    key = (role, px)
    if key not in _font_cache:
        fam, ttf, var = FONTS[role]
        f = ImageFont.truetype(f"C:/Windows/Fonts/{ttf}", px)
        if var:
            f.set_variation_by_name(var)
        _font_cache[key] = f
    return _font_cache[key]


# ------------------------------------------------------------------ elements
@dataclass
class Text:
    x: float; y: float; w: float; h: float
    paras: list                              # [str | [(text, {style})...] | {"runs": ..., "after": pt}]
    size: float = 14
    color: str = "15181C"
    role: str = "body"
    bold: bool = False
    align: str = "l"
    valign: str = "t"
    pitch: float = 1.22
    title: bool = False                      # goes into the slide's real title placeholder
    after: float = 0                         # space after each paragraph, pt
    name: str = ""


@dataclass
class Rect:
    x: float; y: float; w: float; h: float
    fill: str | None = None
    line: str | None = None
    lw: float = 1.0
    dash: bool = False
    oval: bool = False
    name: str = ""


@dataclass
class Line:
    x1: float; y1: float; x2: float; y2: float
    color: str = "8A929C"
    lw: float = 1.25
    dash: bool = False
    arrow: str | None = None                 # "end" | "start" | "both"
    name: str = ""


@dataclass
class Pic:
    path: str
    x: float; y: float; w: float; h: float
    name: str = ""
    alt: str = ""


@dataclass
class Slide:
    els: list = field(default_factory=list)
    notes: str = ""
    bg: str = "15171A"
    section: str = ""

    def add(self, *e):
        self.els.extend(e)
        return self


def pic_fit(path, x, y, w, h, align="c"):
    """Picture scaled to fit inside the box, keeping its shape."""
    iw, ih = Image.open(path).size
    s = min(w / iw, h / ih)
    pw, ph = iw * s, ih * s
    px = x + (w - pw) / 2 if align == "c" else (x if align == "l" else x + w - pw)
    return Pic(str(path), px, y + (h - ph) / 2, pw, ph)


# ------------------------------------------------------------------ text helpers
def _runs(p, el: Text):
    if isinstance(p, dict):
        p = p["runs"]
    if isinstance(p, str):
        p = [(p, {})]
    return [(t, {"color": el.color, "bold": el.bold, "role": el.role, "size": el.size, **st}) for t, st in p]


def _para_after(p, el):
    return p.get("after", el.after) if isinstance(p, dict) else el.after


def _layout(el: Text, scale: float):
    """Word-wrap with real font metrics. Returns lines: (y_px_baseline, [(x_px, text, style)...], width)."""
    out = []
    y = 0.0
    maxw = el.w * scale
    for p in el.paras:
        runs = _runs(p, el)
        pitch_px = max(st["size"] for _, st in runs) * el.pitch / 72 * scale
        tokens = []
        for text, st in runs:
            parts = text.split("\n")
            for k, part in enumerate(parts):
                if k:
                    tokens.append(("\n", st))
                for word in part.split(" "):
                    tokens.append((word, st))
                    tokens.append((" ", st))
                if tokens and tokens[-1][0] == " ":
                    tokens.pop()
        line, lw = [], 0.0
        lines = []
        for tok, st in tokens:
            if tok == "\n":
                lines.append((line, lw)); line, lw = [], 0.0
                continue
            f = pil_font(st["role"], st["bold"], max(1, round(st["size"] / 72 * scale)))
            tw = f.getlength(tok)
            if tok != " " and lw + tw > maxw and line:
                while line and line[-1][1] == " ":
                    lw -= line[-1][3]; line.pop()
                lines.append((line, lw)); line, lw = [], 0.0
            if tok == " " and not line:
                continue
            line.append((lw, tok, st, tw)); lw += tw
        lines.append((line, lw))
        for ln, w in lines:
            out.append((y + pitch_px * 0.81, ln, w, pitch_px))
            y += pitch_px
        y += _para_after(p, el) / 72 * scale
    return out, y


# ------------------------------------------------------------------ renderer (PNG)
def render(slide: Slide, path: Path, px_w=2400):
    scale = px_w / SW
    img = Image.new("RGB", (px_w, round(SH * scale)), hexrgb(slide.bg))
    d = ImageDraw.Draw(img)
    for e in slide.els:
        if isinstance(e, Rect):
            box = [e.x * scale, e.y * scale, (e.x + e.w) * scale, (e.y + e.h) * scale]
            w = max(1, round(e.lw / 72 * scale)) if e.line else 0
            fn = d.ellipse if e.oval else d.rectangle
            fn(box, fill=hexrgb(e.fill) if e.fill else None, outline=hexrgb(e.line) if e.line else None, width=w)
            if e.dash and e.line:   # paint over the outline with gaps
                _dash_rect(d, box, hexrgb(slide.bg) if not e.fill else hexrgb(e.fill), w, scale)
        elif isinstance(e, Line):
            _line(d, e, scale)
        elif isinstance(e, Pic):
            im = Image.open(e.path).convert("RGBA")
            im = im.resize((max(1, round(e.w * scale)), max(1, round(e.h * scale))), Image.LANCZOS)
            img.paste(im, (round(e.x * scale), round(e.y * scale)), im)
        elif isinstance(e, Text):
            lines, total = _layout(e, scale)
            oy = e.y * scale
            if e.valign == "m":
                oy += (e.h * scale - total) / 2
            elif e.valign == "b":
                oy += e.h * scale - total
            for base, ln, w, _ in lines:
                ox = e.x * scale + {"l": 0, "c": (e.w * scale - w) / 2, "r": e.w * scale - w}[e.align]
                for x, tok, st, _tw in ln:
                    f = pil_font(st["role"], st["bold"], max(1, round(st["size"] / 72 * scale)))
                    d.text((ox + x, oy + base), tok, font=f, fill=hexrgb(st["color"]), anchor="ls")
    img.save(path)
    return img


def _dash_rect(d, box, gapcol, w, scale):
    x0, y0, x1, y1 = box
    step, gap = 0.08 * scale, 0.05 * scale
    for (ax, ay, bx, by) in ((x0, y0, x1, y0), (x0, y1, x1, y1), (x0, y0, x0, y1), (x1, y0, x1, y1)):
        L = ((bx - ax) ** 2 + (by - ay) ** 2) ** 0.5
        t = step
        while t < L:
            s0, s1 = t / L, min(t + gap, L) / L
            d.line([(ax + (bx - ax) * s0, ay + (by - ay) * s0), (ax + (bx - ax) * s1, ay + (by - ay) * s1)],
                   fill=gapcol, width=w + 1)
            t += step + gap


def _line(d, e: Line, scale):
    import math
    x1, y1, x2, y2 = e.x1 * scale, e.y1 * scale, e.x2 * scale, e.y2 * scale
    w = max(1, round(e.lw / 72 * scale))
    col = hexrgb(e.color)
    L = math.hypot(x2 - x1, y2 - y1) or 1
    ux, uy = (x2 - x1) / L, (y2 - y1) / L
    ah = max(7.0, e.lw * 4.2) / 72 * scale          # arrowhead length
    sx1, sy1, sx2, sy2 = x1, y1, x2, y2
    if e.arrow in ("end", "both"):
        sx2, sy2 = x2 - ux * ah * 0.8, y2 - uy * ah * 0.8
    if e.arrow in ("start", "both"):
        sx1, sy1 = x1 + ux * ah * 0.8, y1 + uy * ah * 0.8
    if e.dash:
        seg, gap = 0.07 * scale, 0.045 * scale
        t, Ls = 0.0, math.hypot(sx2 - sx1, sy2 - sy1)
        while t < Ls:
            t2 = min(t + seg, Ls)
            d.line([(sx1 + ux * t, sy1 + uy * t), (sx1 + ux * t2, sy1 + uy * t2)], fill=col, width=w)
            t = t2 + gap
    else:
        d.line([(sx1, sy1), (sx2, sy2)], fill=col, width=w)

    def head(px, py, dx, dy):
        hw = ah * 0.42
        d.polygon([(px, py), (px - dx * ah - dy * hw, py - dy * ah + dx * hw),
                   (px - dx * ah + dy * hw, py - dy * ah - dx * hw)], fill=col)
    if e.arrow in ("end", "both"):
        head(x2, y2, ux, uy)
    if e.arrow in ("start", "both"):
        head(x1, y1, -ux, -uy)


# ------------------------------------------------------------------ pptx writer
def _rgb(h):
    return RGBColor.from_string(h)


def _strip_style(shape):
    st = shape._element.find(".//{http://schemas.openxmlformats.org/presentationml/2006/main}style")
    if st is not None:
        st.getparent().remove(st)


def write_pptx(slides: list[Slide], path: Path, title="", author=""):
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(SW), Inches(SH)
    prs.core_properties.title = title
    prs.core_properties.author = author
    blank = prs.slide_layouts[5]
    for s in slides:
        sl = prs.slides.add_slide(blank)
        sl.background.fill.solid()
        sl.background.fill.fore_color.rgb = _rgb(s.bg)
        for e in s.els:
            if isinstance(e, Rect):
                shp = sl.shapes.add_shape(MSO_SHAPE.OVAL if e.oval else MSO_SHAPE.RECTANGLE,
                                          Inches(e.x), Inches(e.y), Inches(e.w), Inches(e.h))
                _strip_style(shp)
                if e.fill:
                    shp.fill.solid(); shp.fill.fore_color.rgb = _rgb(e.fill)
                else:
                    shp.fill.background()
                if e.line:
                    shp.line.color.rgb = _rgb(e.line); shp.line.width = Pt(e.lw)
                    if e.dash:
                        shp.line.dash_style = MSO_LINE_DASH_STYLE.DASH
                else:
                    shp.line.fill.background()
                if e.name:
                    shp.name = e.name
            elif isinstance(e, Line):
                c = sl.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(e.x1), Inches(e.y1), Inches(e.x2), Inches(e.y2))
                _strip_style(c)
                c.line.color.rgb = _rgb(e.color); c.line.width = Pt(e.lw)
                if e.dash:
                    c.line.dash_style = MSO_LINE_DASH_STYLE.DASH
                ln = c.line._get_or_add_ln()
                ns = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
                if e.arrow in ("end", "both"):
                    etree.SubElement(ln, ns + "tailEnd", type="triangle", w="med", len="med")
                if e.arrow in ("start", "both"):
                    etree.SubElement(ln, ns + "headEnd", type="triangle", w="med", len="med")
                if e.name:
                    c.name = e.name
            elif isinstance(e, Pic):
                p = sl.shapes.add_picture(e.path, Inches(e.x), Inches(e.y), Inches(e.w), Inches(e.h))
                p.name = e.name or Path(e.path).stem
                p._element.nvPicPr.cNvPr.set("descr", e.alt)
            elif isinstance(e, Text):
                if e.title:
                    tb = sl.shapes.title
                    tb.left, tb.top, tb.width, tb.height = Inches(e.x), Inches(e.y), Inches(e.w), Inches(e.h)
                else:
                    tb = sl.shapes.add_textbox(Inches(e.x), Inches(e.y), Inches(e.w), Inches(e.h))
                tf = tb.text_frame
                tf.word_wrap = True
                tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
                tf.vertical_anchor = {"t": MSO_ANCHOR.TOP, "m": MSO_ANCHOR.MIDDLE, "b": MSO_ANCHOR.BOTTOM}[e.valign]
                bodyPr = tf._txBody.find("{http://schemas.openxmlformats.org/drawingml/2006/main}bodyPr")
                for ch in list(bodyPr):
                    bodyPr.remove(ch)
                for i, p in enumerate(e.paras):
                    para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
                    runs = _runs(p, e)
                    para.alignment = {"l": PP_ALIGN.LEFT, "c": PP_ALIGN.CENTER, "r": PP_ALIGN.RIGHT}[e.align]
                    para.line_spacing = Pt(max(st["size"] for _, st in runs) * e.pitch)
                    para.space_after = Pt(_para_after(p, e))
                    for text, st in runs:
                        parts = text.split("\n")
                        for k, part in enumerate(parts):
                            if k:
                                para.add_line_break()
                            r = para.add_run()
                            r.text = part
                            fam = FONTS[st["role"]][0]
                            r.font.name = fam
                            r.font.size = Pt(st["size"])
                            r.font.bold = bool(st["bold"]) and st["role"] in ("body", "mono")
                            r.font.color.rgb = _rgb(st["color"])
                if e.name:
                    tb.name = e.name
        if s.notes:
            sl.notes_slide.notes_text_frame.text = s.notes
    prs.save(path)


def write_pdf(pngs: list[Path], path: Path):
    ims = [Image.open(p).convert("RGB") for p in pngs]
    dpi = ims[0].width / SW
    ims[0].save(path, save_all=True, append_images=ims[1:], resolution=dpi)
