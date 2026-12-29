"""Small helpers on top of python-pptx: theme, two layouts, text, tables, shapes. All native, editable."""
import copy, re
from lxml import etree
from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_THEME_COLOR as TC, MSO_LINE_DASH_STYLE as DASH
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE, PP_PLACEHOLDER
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches as I, Pt, Emu

NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
INK, GREY, RULE = "fg", "mute", "rule"          # follow the slide's background, see GROUND
DARK, WHITE, MIST = TC.TEXT_1, TC.BACKGROUND_1, TC.BACKGROUND_2
YELLOW, TEAL, RED, GREEN, SLATE, PALETEAL = (TC.ACCENT_1, TC.ACCENT_2, TC.ACCENT_3, TC.ACCENT_4, TC.ACCENT_5, TC.ACCENT_6)
# background -> (theme colour, text, quiet text, table rule)
GROUND = {"Facts": ("bg2", DARK, SLATE, SLATE), "Rover": ("accent1", DARK, DARK, DARK),
          "Simulation": ("accent2", WHITE, PALETEAL, PALETEAL), "Problem": ("accent3", WHITE, WHITE, WHITE)}
NOW = {}


def col(c): return NOW[c] if isinstance(c, str) else c
THEME = dict(dk1="0C2B30", lt1="FFFFFF", dk2="41595C", lt2="EDF3F1", accent1="FFBC1F", accent2="0B4F55", accent3="C92F1B",
             accent4="2E8B68", accent5="41595C", accent6="BFDCD8", hlink="0B4F55", folHlink="41595C")


def new_deck():
    prs = Presentation()
    prs.slide_width, prs.slide_height = I(13.333), I(7.5)
    m = prs.slide_master
    # theme colours + fonts
    rel = [r for r in m.part.rels.values() if r.reltype.endswith("/theme")][0]
    t = etree.fromstring(rel.target_part.blob)
    for k, v in THEME.items():
        e = t.find(f".//{{{NS}}}clrScheme/{{{NS}}}{k}")
        for c in list(e): e.remove(c)
        etree.SubElement(e, f"{{{NS}}}srgbClr", val=v)
    t.find(f".//{{{NS}}}clrScheme").set("name", "Vishwa Rover")
    t.find(f".//{{{NS}}}majorFont/{{{NS}}}latin").set("typeface", "Franklin Gothic Demi Cond")
    t.find(f".//{{{NS}}}minorFont/{{{NS}}}latin").set("typeface", "Calibri")
    rel.target_part._blob = etree.tostring(t, xml_declaration=True, encoding="UTF-8", standalone=True)
    # master placeholders
    for ph in m.placeholders:
        ty = ph.placeholder_format.type
        if ty == PP_PLACEHOLDER.TITLE:
            place(ph, .7, .45, 11.93, .75)
            ph.text_frame.vertical_anchor = MSO_ANCHOR.TOP
            zero(ph.text_frame)
        elif ty == PP_PLACEHOLDER.BODY: place(ph, .7, 1.6, 11.93, 5)
        elif ty == PP_PLACEHOLDER.SLIDE_NUMBER: place(ph, 11.63, 6.98, 1.0, .25); zero(ph.text_frame)
        elif ty == PP_PLACEHOLDER.DATE: place(ph, .7, 6.98, 2, .25)
        else: place(ph, 4, 6.98, 5, .25)
    ts = m._element.find(qn("p:txStyles")).find(qn("p:titleStyle")).find(qn("a:lvl1pPr"))
    ts.set("algn", "l"); ts.find(qn("a:defRPr")).set("sz", "4000")
    make_layouts(m)
    return prs


def make_layouts(m):
    """One layout per background, each also with a photo version. The background sits on the layout, not on the slides."""
    L = list(m.slide_layouts)
    by = {l.name: l for l in L}
    T_, P_ = by["Title Only"], by["Picture with Caption"]
    get = lambda l, ty: copy.deepcopy([p for p in l.placeholders if p.placeholder_format.type == ty][0]._element)
    title, num, pict = get(T_, PP_PLACEHOLDER.TITLE), get(T_, PP_PLACEHOLDER.SLIDE_NUMBER), get(P_, PP_PLACEHOLDER.PICTURE)
    names = ["Facts", "Rover", "Simulation", "Problem", "Facts, photo", "Rover, photo"]
    for l in L[len(names):]: m.slide_layouts.remove(l)
    for l, name in zip(L, names):
        l.name = name; bg, fg, mute, _ = GROUND[name.split(",")[0]]
        tree = l.shapes._spTree
        for sp in list(tree.findall(qn("p:sp"))): tree.remove(sp)
        for e in [title, num] + ([pict] if "photo" in name else []): tree.append(copy.deepcopy(e))
        for i, e in enumerate(tree.findall(qn("p:sp"))): e.find(".//" + qn("p:cNvPr")).set("id", str(i + 2))
        l._element.set("type", "picTx" if "photo" in name else "titleOnly"); l._element.set("userDrawn", "1")
        c = l._element.find(qn("p:cSld"))
        for e in c.findall(qn("p:bg")): c.remove(e)
        c.insert(0, etree.fromstring(f'<p:bg xmlns:p="{c.nsmap["p"]}" xmlns:a="{NS}"><p:bgPr><a:solidFill><a:schemeClr val="{bg}"/></a:solidFill><a:effectLst/></p:bgPr></p:bg>'))
        for ph in l.placeholders:
            ty = ph.placeholder_format.type
            for x in ph._element.iter(qn("a:lstStyle")):
                for k in list(x): x.remove(k)
                if ty != PP_PLACEHOLDER.PICTURE:
                    p = etree.SubElement(x, qn("a:lvl1pPr"))
                    if ty == PP_PLACEHOLDER.SLIDE_NUMBER: p.set("algn", "r")
                    d = etree.SubElement(p, qn("a:defRPr"))
                    if ty == PP_PLACEHOLDER.SLIDE_NUMBER: d.set("sz", "1200")
                    etree.SubElement(etree.SubElement(d, qn("a:solidFill")), qn("a:schemeClr"),
                                     val={DARK: "tx1", WHITE: "bg1", SLATE: "accent5", PALETEAL: "accent6"}[fg if ty == PP_PLACEHOLDER.TITLE else mute])
            if ty == PP_PLACEHOLDER.TITLE:
                place(ph, .7, .45, 11.93, .75); ph._element.find(".//" + qn("a:bodyPr")).attrib.pop("anchor", None)
            elif ty == PP_PLACEHOLDER.SLIDE_NUMBER: place(ph, 11.63, 6.98, 1.0, .25)
            else: place(ph, 7.6, 0, 5.733, 7.5)


def place(s, x, y, w, h): s.left, s.top, s.width, s.height = I(x), I(y), I(w), I(h)
def zero(tf): tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0


def slide(prs, title, notes, ground="Facts", photo=False, num=True):
    lay = [l for l in prs.slide_layouts if l.name == ground + (", photo" if photo else "")][0]
    NOW.update(zip(("fg", "mute", "rule"), GROUND[ground][1:]))
    s = prs.slides.add_slide(lay)
    s.shapes.title.text = title
    if num:
        src = [p for p in lay.placeholders if p.placeholder_format.type == PP_PLACEHOLDER.SLIDE_NUMBER][0]
        el = copy.deepcopy(src._element)
        s.shapes._spTree.append(el)
        el.find(".//" + qn("p:cNvPr")).set("id", str(900))
    s.notes_slide.notes_text_frame.text = notes.strip()
    return s


def runs(p, spec, size, color, bold, font=None):
    """'plain **strong** plain'"""
    for k, part in enumerate(re.split(r"\*\*", spec)):
        if not part: continue
        r = p.add_run(); r.text = part; r.font.size = Pt(size + 2 if size <= 24 else size); r.font.color.theme_color = col(color)
        if font: r.font.name = font
        elif k % 2 or bold: r.font.bold = True


def text(s, x, y, w, h, paras, size=20, color=INK, bold=False, align="l", valign="t", after=10, name=None, pitch=None, font=None):
    b = s.shapes.add_textbox(I(x), I(y), I(w), I(h)); tf = b.text_frame; tf.word_wrap = True; zero(tf)
    tf.vertical_anchor = {"t": MSO_ANCHOR.TOP, "m": MSO_ANCHOR.MIDDLE, "b": MSO_ANCHOR.BOTTOM}[valign]
    for i, t in enumerate([paras] if isinstance(paras, str) else paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = {"l": PP_ALIGN.LEFT, "c": PP_ALIGN.CENTER, "r": PP_ALIGN.RIGHT}[align]
        p.space_after = Pt(after)
        if pitch: p.line_spacing = pitch
        runs(p, t, size, color, bold, font)
    if name: b.name = name
    return b


def nostyle(sh):
    st = sh._element.find(qn("p:style"))
    if st is not None: sh._element.remove(st)


def shape(s, kind, x, y, w, h, fill=None, line=None, lw=1, rot=0, name=None, dash=False):
    sh = s.shapes.add_shape(kind, I(x), I(y), I(w), I(h)); nostyle(sh)
    if fill is None: sh.fill.background()
    else: sh.fill.solid(); sh.fill.fore_color.theme_color = col(fill)
    if line is None: sh.line.fill.background()
    else:
        sh.line.color.theme_color = col(line); sh.line.width = Pt(lw)
        if dash: sh.line.dash_style = DASH.DASH
    sh.rotation = rot
    if name: sh.name = name
    return sh


def rect(s, *a, **k): return shape(s, MSO_SHAPE.RECTANGLE, *a, **k)


def node(s, x, y, w, h, head, sub=None, fill=DARK, ink=WHITE, line=None, size=20, subsize=14):
    b = rect(s, x, y, w, h, fill=fill, line=line, lw=1.5, name=head)
    tf = b.text_frame; tf.word_wrap = True; zero(tf); tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER; runs(p, head, size, ink, False, "+mj-lt")
    if sub:
        p = tf.add_paragraph(); p.alignment = PP_ALIGN.CENTER; runs(p, sub, subsize, ink, False)
    return b


def line(s, x1, y1, x2, y2, color=INK, lw=1.75, end=False, start=False, dash=False, name="line"):
    c = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, I(x1), I(y1), I(x2), I(y2)); nostyle(c)
    c.line.color.theme_color = col(color); c.line.width = Pt(lw); c.name = name
    if dash: c.line.dash_style = DASH.DASH
    ln = c.line._get_or_add_ln()
    if start: etree.SubElement(ln, qn("a:headEnd"), type="triangle", w="med", len="med")
    if end: etree.SubElement(ln, qn("a:tailEnd"), type="triangle", w="med", len="med")
    return c


def arc(s, x, y, w, h, a1, a2, color=INK, lw=2, end=True, start=False, name="arc"):
    """clockwise from a1 to a2, degrees, 0 = right, 90 = down"""
    sh = shape(s, MSO_SHAPE.ARC, x, y, w, h, line=color, lw=lw, name=name)
    av = sh._element.spPr.find(qn("a:prstGeom")).find(qn("a:avLst"))
    for c in list(av): av.remove(c)
    for n, v in (("adj1", a1), ("adj2", a2)):
        etree.SubElement(av, qn("a:gd"), name=n, fmla=f"val {int(v % 360 * 60000)}")
    ln = sh.line._get_or_add_ln()
    if start: etree.SubElement(ln, qn("a:headEnd"), type="triangle", w="med", len="med")
    if end: etree.SubElement(ln, qn("a:tailEnd"), type="triangle", w="med", len="med")
    return sh


def table(s, x, y, widths, rows, size=16, rowh=.55, headh=.42, name="table", big=(0,), bigsize=20, fill={}, tint={}, pad=.12):
    """big: columns in the title face. fill: {column: colour}. tint: {column: text colour}. A cell starting with ! is red."""
    gf = s.shapes.add_table(len(rows), len(widths), I(x), I(y), I(sum(widths)), I(headh + rowh * (len(rows) - 1)))
    gf.name = name; tb = gf.table
    pr = tb._tbl.tblPr
    pr.find(qn("a:tableStyleId")).text = "{2D5ABB26-0587-4C30-8999-92F81FD0307C}"
    pr.set("bandRow", "0"); pr.set("firstRow", "1")
    for i, w in enumerate(widths): tb.columns[i].width = I(w)
    val = {DARK: "tx1", SLATE: "accent5", PALETEAL: "accent6", WHITE: "bg1"}[col(RULE)]
    for r, row in enumerate(rows):
        tb.rows[r].height = I(rowh if r else headh)
        for c, t in enumerate(row):
            cell = tb.cell(r, c); cell.margin_left = I(.2 if c in fill else 0); cell.margin_right = I(pad)
            cell.margin_top = cell.margin_bottom = I(.04)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            if c in fill: cell.fill.solid(); cell.fill.fore_color.theme_color = fill[c]
            p = cell.text_frame.paragraphs[0]; cell.text_frame.word_wrap = True
            ink = tint.get(c, DARK if c in fill else INK); red = t.startswith("!"); t = t.lstrip("!")
            if not r: runs(p, t, 14, DARK if c in fill else GREY, True)
            elif c in big: runs(p, t, bigsize, RED if red else ink, False, "+mj-lt")
            else: runs(p, t, size, RED if red else ink, False)
            tc = cell._tc.get_or_add_tcPr()
            b = etree.Element(qn("a:lnB"), w=str(int(12700 * (.75 if r else 2))))
            f = etree.SubElement(b, qn("a:solidFill")); etree.SubElement(f, qn("a:schemeClr"), val=val)
            tc.insert(0, b)
    return gf


def pic(s, path, x, y, w=None, h=None, alt="", border=False):
    p = s.shapes.add_picture(path, I(x), I(y), I(w) if w else None, I(h) if h else None)
    p._element.nvPicPr.cNvPr.set("descr", alt)
    if border: p.line.color.theme_color = col(RULE); p.line.width = Pt(1)
    return p


def photo(s, x, y, w, h, n, head, how, tmp):
    """Real picture placeholder, filled with a grey 'photo needed' picture. Delete it, click the icon, pick a photo."""
    k = 200; im = Image.new("RGB", (int(w * k), int(h * k)), "#0C2B30"); d = ImageDraw.Draw(im)
    f = lambda z, b=0: ImageFont.truetype("C:/Windows/Fonts/" + ("FRADMCN.TTF" if b else "calibri.ttf"), int(z / 72 * k))
    lines = [("Photo needed " + str(n), f(18, 1), "#FFBC1F"), (head, f(34, 1), "#FFFFFF")] + [(t, f(16), "#BFDCD8") for t in how]
    hs = [l[1].size * 1.45 for l in lines]; yy = (h * k - sum(hs)) / 2
    for (t, fo, c), q in zip(lines, hs):
        assert fo.getlength(t) < w * k * .94, t
        d.text((w * k / 2, yy), t, font=fo, fill=c, anchor="ma"); yy += q
    fn = f"{tmp}/photo_needed_{n}.png"; im.save(fn)
    ph = [p for p in s.placeholders if p.placeholder_format.type == PP_PLACEHOLDER.PICTURE][0]
    place(ph, x, y, w, h)
    q = ph.insert_picture(fn); place(q, x, y, w, h); q.name = f"Photo {n}"
    q._element.nvPicPr.cNvPr.set("descr", f"Photo needed: {head}. " + " ".join(how))


def realphoto(s, x, y, w, h, fn, alt, name="Photo"):
    """A real photo in the slide's picture placeholder (right-click, Change Picture, to swap it)."""
    ph = [p for p in s.placeholders if p.placeholder_format.type == PP_PLACEHOLDER.PICTURE][0]
    place(ph, x, y, w, h); q = ph.insert_picture(fn); place(q, x, y, w, h); q.name = name
    q._element.nvPicPr.cNvPr.set("descr", alt)
