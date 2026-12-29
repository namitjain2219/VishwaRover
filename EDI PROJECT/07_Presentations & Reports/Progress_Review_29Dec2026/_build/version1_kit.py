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
INK, GREY, RED, AMBER, LINE, PALE, WHITE = (TC.TEXT_1, TC.TEXT_2, TC.ACCENT_1, TC.ACCENT_2, TC.ACCENT_3, TC.BACKGROUND_2, TC.BACKGROUND_1)
THEME = dict(dk1="1B1B1B", lt1="FFFFFF", dk2="5C5C5C", lt2="EFEFEF", accent1="C23B12", accent2="D9921A",
             accent3="B9B9B9", accent4="2F6F4F", accent5="2B5C8A", accent6="7A5C3E", hlink="2B5C8A", folHlink="5C5C5C")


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
    t.find(f".//{{{NS}}}majorFont/{{{NS}}}latin").set("typeface", "Franklin Gothic Medium")
    t.find(f".//{{{NS}}}minorFont/{{{NS}}}latin").set("typeface", "Calibri")
    rel.target_part._blob = etree.tostring(t, xml_declaration=True, encoding="UTF-8", standalone=True)
    # keep two layouts: title only, picture + caption
    keep = {"Title Only", "Picture with Caption"}
    lst = m.slide_layouts
    for lay in [l for l in lst if l.name not in keep]:
        lst.remove(lay)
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
    ts.set("algn", "l"); ts.find(qn("a:defRPr")).set("sz", "3200")
    for l in m.slide_layouts:
        for ph in list(l.placeholders):
            ty = ph.placeholder_format.type
            if ty in (PP_PLACEHOLDER.DATE, PP_PLACEHOLDER.FOOTER, PP_PLACEHOLDER.BODY):
                ph._element.getparent().remove(ph._element)
            elif ty == PP_PLACEHOLDER.SLIDE_NUMBER: place(ph, 11.63, 6.98, 1.0, .25)
            elif ty == PP_PLACEHOLDER.TITLE:
                place(ph, .7, .45, 11.93, .75)
                for x in ph._element.iter(qn("a:lstStyle")):
                    for c in list(x): x.remove(c)
                bp = ph._element.find(".//" + qn("a:bodyPr")); bp.attrib.pop("anchor", None)
            elif ty == PP_PLACEHOLDER.PICTURE: place(ph, 6.6, 1.5, 6.03, 4.9)
        if l.name == "Picture with Caption": l.name = "Title and photo"
    return prs


def place(s, x, y, w, h): s.left, s.top, s.width, s.height = I(x), I(y), I(w), I(h)
def zero(tf): tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0


def slide(prs, title, notes, photo=False, num=True):
    lay = [l for l in prs.slide_layouts if (l.name == "Title and photo") == photo][0]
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
        r = p.add_run(); r.text = part; r.font.size = Pt(size + 2 if size <= 24 else size); r.font.color.theme_color = color
        if k % 2 or bold: r.font.bold = True


def text(s, x, y, w, h, paras, size=20, color=INK, bold=False, align="l", valign="t", after=10, name=None, pitch=None):
    b = s.shapes.add_textbox(I(x), I(y), I(w), I(h)); tf = b.text_frame; tf.word_wrap = True; zero(tf)
    tf.vertical_anchor = {"t": MSO_ANCHOR.TOP, "m": MSO_ANCHOR.MIDDLE, "b": MSO_ANCHOR.BOTTOM}[valign]
    for i, t in enumerate([paras] if isinstance(paras, str) else paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = {"l": PP_ALIGN.LEFT, "c": PP_ALIGN.CENTER, "r": PP_ALIGN.RIGHT}[align]
        p.space_after = Pt(after)
        if pitch: p.line_spacing = pitch
        runs(p, t, size, color, bold)
    if name: b.name = name
    return b


def nostyle(sh):
    st = sh._element.find(qn("p:style"))
    if st is not None: sh._element.remove(st)


def shape(s, kind, x, y, w, h, fill=None, line=None, lw=1, rot=0, name=None, dash=False):
    sh = s.shapes.add_shape(kind, I(x), I(y), I(w), I(h)); nostyle(sh)
    if fill is None: sh.fill.background()
    else: sh.fill.solid(); sh.fill.fore_color.theme_color = fill
    if line is None: sh.line.fill.background()
    else:
        sh.line.color.theme_color = line; sh.line.width = Pt(lw)
        if dash: sh.line.dash_style = DASH.DASH
    sh.rotation = rot
    if name: sh.name = name
    return sh


def rect(s, *a, **k): return shape(s, MSO_SHAPE.RECTANGLE, *a, **k)


def node(s, x, y, w, h, head, sub=None, line=INK, lw=1.25, name=None, size=18):
    b = rect(s, x, y, w, h, fill=WHITE, line=line, lw=lw, name=name or head)
    tf = b.text_frame; tf.word_wrap = True; zero(tf); tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER; runs(p, head, size, INK, True)
    if sub:
        p = tf.add_paragraph(); p.alignment = PP_ALIGN.CENTER; runs(p, sub, 14, GREY, False)
    return b


def line(s, x1, y1, x2, y2, color=INK, lw=1.75, end=False, start=False, dash=False, name="line"):
    c = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, I(x1), I(y1), I(x2), I(y2)); nostyle(c)
    c.line.color.theme_color = color; c.line.width = Pt(lw); c.name = name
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


def table(s, x, y, widths, rows, size=16, rowh=.55, headh=.42, name="table", strong=0):
    gf = s.shapes.add_table(len(rows), len(widths), I(x), I(y), I(sum(widths)), I(headh + rowh * (len(rows) - 1)))
    gf.name = name; tb = gf.table
    pr = tb._tbl.tblPr
    pr.find(qn("a:tableStyleId")).text = "{2D5ABB26-0587-4C30-8999-92F81FD0307C}"
    pr.set("bandRow", "0"); pr.set("firstRow", "1")
    for i, w in enumerate(widths): tb.columns[i].width = I(w)
    for r, row in enumerate(rows):
        tb.rows[r].height = I(rowh if r else headh)
        for c, t in enumerate(row):
            cell = tb.cell(r, c); cell.margin_left = 0; cell.margin_right = I(.12)
            cell.margin_top = cell.margin_bottom = I(.05)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE if r else MSO_ANCHOR.BOTTOM
            tf = cell.text_frame; tf.word_wrap = True
            runs(tf.paragraphs[0], t, size if r else 14, INK if r else GREY, r > 0 and c == strong)
            tc = cell._tc.get_or_add_tcPr()
            b = etree.Element(qn("a:lnB"), w=str(int(12700 * (.75 if r else 1.25))))
            f = etree.SubElement(b, qn("a:solidFill")); etree.SubElement(f, qn("a:schemeClr"), val="accent3" if r else "tx1")
            tc.insert(0, b)
    return gf


def pic(s, path, x, y, w=None, h=None, alt="", border=False):
    p = s.shapes.add_picture(path, I(x), I(y), I(w) if w else None, I(h) if h else None)
    p._element.nvPicPr.cNvPr.set("descr", alt)
    if border: p.line.color.theme_color = LINE; p.line.width = Pt(.75)
    return p


def photo(s, x, y, w, h, n, head, how, tmp):
    """Real picture placeholder, filled with a grey 'photo needed' picture. Delete it, click the icon, pick a photo."""
    k = 200; im = Image.new("RGB", (int(w * k), int(h * k)), "#E4E4E4"); d = ImageDraw.Draw(im)
    f = lambda z, b=0: ImageFont.truetype("C:/Windows/Fonts/" + ("framd.ttf" if b else "FRABK.TTF"), int(z / 72 * k))
    lines = [("PHOTO NEEDED " + str(n), f(14, 1), "#C23B12"), (head, f(22, 1), "#1B1B1B")] + [(t, f(15), "#444444") for t in how]
    hs = [l[1].size * 1.45 for l in lines]; yy = (h * k - sum(hs)) / 2
    for (t, fo, c), q in zip(lines, hs):
        assert fo.getlength(t) < w * k * .94, t
        d.text((w * k / 2, yy), t, font=fo, fill=c, anchor="ma"); yy += q
    fn = f"{tmp}/photo_needed_{n}.png"; im.save(fn)
    ph = [p for p in s.placeholders if p.placeholder_format.type == PP_PLACEHOLDER.PICTURE][0]
    place(ph, x, y, w, h)
    q = ph.insert_picture(fn); place(q, x, y, w, h); q.name = f"Photo {n}"
    q._element.nvPicPr.cNvPr.set("descr", f"Photo needed: {head}. " + " ".join(how))
