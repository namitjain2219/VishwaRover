"""chapters/*.md + drawings + real project code -> the code guide PDF.  Run from the project folder: python <this> <out.pdf>"""
import html, re, sys, time
from pathlib import Path
sys.dont_write_bytecode = True
import pymupdf
from markdown_it import MarkdownIt
from pygments import lex
from pygments.lexers import get_lexer_by_name
from pygments.token import Comment, Keyword, Name, Number, String
H = Path(__file__).resolve().parent; sys.path.insert(0, str(H))
import figs_new as N
OUT = Path(sys.argv[1]); V = Path.cwd(); IMG = Path("D:/VishwaRover-data/explained_pdf_source/img"); esc = html.escape
LX = {".py": "python", ".h": "cpp", ".ino": "cpp", ".js": "js", ".css": "css", ".html": "html", ".yaml": "yaml", ".bat": "bat"}
LN = {".py": "Python", ".h": "C++", ".ino": "C++", ".js": "JavaScript", ".css": "CSS", ".html": "HTML", ".yaml": "YAML", ".bat": "Batch"}
NOIP = lambda s: re.sub(r"\b(?!127\.0\.0\.1\b)\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", "<address hidden>", s)
DIRS = "firmware/rover_esp32 common sensors capture calibration depth mapping dashboard dashboard/static simworld tests".split()
ALL = sorted(p for d in ["."] + DIRS for p in (V / d).glob("*") if p.suffix in LX and p.name not in ("secrets.h", "secrets.yaml", "__init__.py"))
ALL = {p.relative_to(V).as_posix(): len(p.read_text(encoding="utf-8").splitlines()) for p in ALL}
lang = lambda f: LN[Path(f).suffix]

def code_html(text, lg, first=None):
    cls = lambda t: "cm" if t in Comment else "st" if t in String else "nu" if t in Number else "kw" if t in Keyword else "fn" if t in Name.Function or t in Name.Class else ""
    rows, cur = [], ""
    for tok, val in lex(text, get_lexer_by_name(lg, stripnl=False, ensurenl=False)):
        for i, bit in enumerate(val.split("\n")):
            if i: rows.append(cur); cur = ""
            c = cls(tok); cur += f'<i class="{c}">{esc(bit)}</i>' if c and bit else esc(bit)
    rows.append(cur); ind = lambda r: len(re.match(r" *", re.sub(r"<[^>]+>", "", r))[0])
    return '<div class="code">' + "".join('<div class="l">' + (f'<span class="n">{first + k}</span>' if first else "") + f'<code style="padding-left:{ind(r) + 2}ch;text-indent:-{ind(r) + 2}ch">{r or " "}</code></div>' for k, r in enumerate(rows)) + "</div>"
def snip(m):
    path, mark, n = m[1], m[2].strip(), int(m[3]); assert "secrets" not in path
    ls = (V / path).read_text(encoding="utf-8").splitlines(); hit = [i for i, l in enumerate(ls) if mark in l]; assert hit, (path, mark)
    if len(hit) > 1: print("  note: marker found", len(hit), "times, first used:", path, mark)
    a = hit[0]; part = ls[a:a + n]; ind = min(len(l) - len(l.lstrip()) for l in part if l.strip())
    return f'\n<figure class="snip"><div class="src"><b>{esc(path)}</b>, lines {a + 1} to {a + n}</div>{code_html(NOIP(chr(10).join(l[ind:].rstrip() for l in part)), LX[Path(path).suffix], a + 1)}</figure>\n'.replace("\n\n", "\n")

def groups():
    g = {}
    for f, n in ALL.items():
        k = {"CSS": "HTML and CSS", "HTML": "HTML and CSS"}.get(lang(f), lang(f))
        if k in N.LC: g.setdefault(k, [0, 0]); g[k][0] += n; g[k][1] += 1
    return sorted(((k, *v) for k, v in g.items()), key=lambda r: -r[1])
O = N.OLD
FIG = {"arch": (N.arch, "The whole system on one page. Orange is C++, blue is Python, grey runs in the browser."), "langs": (lambda: N.langs(groups()), "How much of our code is in which language. Tests included. The settings file and the start file are left out."),
 "key": (N.key, "The way of one key press, from the keyboard to the wheels."), "loop": (O["loop"], "The two speeds of the rover program."), "fw": (N.fw, "The files of the rover program. Higher rows use lower rows."),
 "pkgs": (N.pkgs, "A dot means: at least one file in this folder imports something from that folder. In this count, the simulators and test options are included."), "files": (N.files, "Blue: programs. Sand: the files they leave behind."),
 "limits": (O["limits"], "The longest time the wheels can go on turning before a safety layer stops them, as set in the code."), "wiring": (lambda: re.sub(r"ECHO: 5 V, see chapter 3", "ECHO: hear the answer", O["wiring"]), "Which pin does what, drawn from <code>config.h</code>. Power and ground are left out."),
 "zones": (O["zones"], "The zones in front of the sensor, and the factor from <code>forwardScale()</code>."), "estimate": (O["estimate"], "Example with made-up speeds. After the second pass the guess is already closer."),
 "axes": (O["axes"].replace("In the text: heading 90° and 10 cm", "Example: at heading 90°, 10 cm").replace("forwards changes only y.", "forwards change only y."), "The rover's position seen from above."), "wheels": (O["wheels"], "The four wheels from above, front is up."), "stages": (N.stages, "What every drive command has to pass through in <code>driveMotors()</code>."),
 "modes": (O["modes"], "The four modes and what leads from one to the next."), "crumbs": (O["crumbs"], "The breadcrumb trail seen from above."), "scan": (O["scan"], "Left: the five states of the explorer. Right: one look around and its choice (example)."),
 "shoot": (O["shoot"], "One step of a recording. Times are approximate."), "led": (O["led"], "One flash, seen late by both cameras. These are the delays built into the simulator. The real phones have not been measured yet."),
 "nine": (O["nine"], "The board should be photographed everywhere in the picture, near and far, and tilted."), "curve": (O["curve"], "Jump and distance, for the cameras of the simulator."), "pipe": (O["pipe"], "From photos to a finished map."),
 "server": (O["server"], "The parts of the dashboard program and who talks to whom."), "screen": (lambda: N.screen((IMG / "d_live.jpg").as_uri()), "The dashboard with the simulated rover. This is not a picture of a real drive.")}
WHAT = {"test_calibration": "board search, lens numbers, health check", "test_capture": "camera timing, reconnecting, pairs, LED test, recording", "test_dashboard": "the hub's safety rules, server, cameras, jobs", "test_dashboard_browser": "the real page in a real browser: driving, STOP, lost link",
 "test_depth": "distances against the truth, blank walls", "test_mapping": "map, trust, floor plan, change detection", "test_navigator": "routes home and around walls", "test_rover_link_udp": "Wi-Fi link on Windows"}
RES = (H / "test_result.txt").read_text(encoding="utf-8").strip() if (H / "test_result.txt").exists() else "RESULT PENDING"
def tests():
    t = "| File | Tests | What they check |\n|---|---|---|\n"
    for f in sorted(x for x in ALL if x.startswith("tests/")): t += f"| `{Path(f).name}` | {len(re.findall(r'^def test_', (V / f).read_text(encoding='utf-8'), re.M))} | {WHAT[Path(f).stem]} |\n"
    return t + "\n" + RES
FIG = {k: (m() if callable(m) else m, c) for k, (m, c) in FIG.items()}
first = {}; num = 0
def chapter(p):
    global num
    s = p.read_text(encoding="utf-8"); ch = int(p.stem); title = re.match(r"# (.+)", s)[1]; s = s[s.index("\n") + 1:]
    s = s.replace("{{files}}", str(len(ALL))).replace("{{lines}}", f"{sum(ALL.values()):,}").replace("{{tests}}", tests())
    for m in re.finditer(r"^## file: (\S+)\n(.*?)(?=^## |\Z)", s, re.M | re.S):
        q = re.search(r"\*\*What it does\.\*\* (.+?)(?<=[.?!])(?= [A-Z`]|\n|$)", m[2]); assert q, m[1]; d = q[1]; rest = m[2].split("\n\n")[0].split(d, 1)[1].strip(); nx = re.match(r".+?[.?!](?= [A-Z`]|$)", rest)
        if len(d) < 42 and nx: d += " " + nx[0]
        first[m[1]] = (ch, d)
    def fh(m):
        f = m[1]; n = ALL[f]; pt = Path(f)
        return f'\n<div class="file"><h2 id="{f.replace("/", "-")}">{pt.name}</h2><span class="lang">{lang(f)}, {n} lines</span></div>\n'
    s = re.sub(r"^## file: (\S+)$", fh, s, flags=re.M)
    def fg(m):
        global num; num += 1; mk, cap = FIG.pop(m[1]); return f'\n<figure>{mk}<figcaption><b>Figure {num}</b> {cap}</figcaption></figure>\n'
    s = re.sub(r"^@fig (\w+)$", fg, s, flags=re.M); s = re.sub(r"^@@ (\S+) :: (.+?) :: (\d+)$", snip, s, flags=re.M)
    md = MarkdownIt("commonmark", {"html": True}).enable("table"); out = md.render(NOIP(s))
    out = re.sub(r'<pre><code(?: class="language-(\w+)")?>(.*?)</code></pre>', lambda m: code_html(html.unescape(m[2]).rstrip("\n"), m[1] or "text"), out, flags=re.S)
    out = re.sub(r"\b([Cc]hapters?) (\d+)\b", lambda m: f'<a href="#ch{m[2]}">{m[1]} {m[2]}</a>', out)
    return ch, title, re.sub(r"<table>.*?</table>", lambda m: m[0].replace("<table>", '<table class="keep">') if m[0].count("<tr>") <= 8 else m[0], out, flags=re.S)

def build(pages):
    global num, FIG; num = 0; keep = dict(FIG); chs = [chapter(p) for p in sorted((H / "chapters").glob("*.md"))]
    assert not FIG, f"unused figures {list(FIG)}"; FIG = keep
    miss = [f for f in ALL if f not in first and not f.startswith("tests/")]; assert not miss, f"files not explained: {miss}"
    rows = "".join(f'<tr><td><a href="#{f.replace("/", "-")}">{esc(f.replace("firmware/rover_esp32/", ""))}</a></td><td>{lang(f)}</td><td>{ALL[f]}</td><td>{MarkdownIt().renderInline(d)}</td><td>{pages.get(f, 0)}</td></tr>' for f, (c, d) in first.items())
    chs.append((len(chs) + 1, "Every file at a glance", "<p>All files in the order of this guide, with language, number of lines and page. Files without a folder name before them are in the main folder or, in the case of <code>.h</code> and <code>.ino</code>, in <code>firmware/rover_esp32/</code>.</p>" + f'<table class="idx"><thead><tr><th>File</th><th>Language</th><th>Lines</th><th>What it does</th><th>Page</th></tr></thead><tbody>{rows}</tbody></table>'))
    toc = "".join(f'<a class="row" href="#ch{c}"><b>{c}</b><span>{esc(t)}</span><span class="p">{pages.get(c, 0)}</span></a>' for c, t, _ in chs)
    body = "".join(f'<section class="chapter"><h1 id="ch{c}"><span>{c}</span>{esc(t)}</h1>{o}</section>' for c, t, o in chs)
    cover = f'<section class="cover" style="background-image:url({(IMG / "cover_terrain.jpg").as_uri()})"><p class="title">Code<br>guide</p><p class="sub">Vishwa Rover: how the code is built,<br>what each file does, how it does it,<br>and which language it is written in.</p><p class="date">29 December 2026<br>Group 04, CS-F, VIT Pune</p></section>'
    return f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Vishwa Rover code guide</title><style>{(H / "book.css").read_text(encoding="utf-8")}</style></head><body>{cover}<section class="contents"><h1>Contents</h1>{toc}</section>{body}</body></html>', chs

def main():
    from playwright.sync_api import sync_playwright
    tmp = H / "guide.html"; pages = {}
    with sync_playwright() as p:
        b = p.chromium.launch(channel="msedge", headless=True); g = b.new_page(); g.set_default_timeout(120000)
        for k in range(4):
            t0 = time.time(); doc, chs = build(pages); tmp.write_text(doc, encoding="utf-8"); g.goto(tmp.as_uri()); g.evaluate("()=>document.fonts.ready")
            wide = g.evaluate("()=>{const o=[];for(const s of document.querySelectorAll('svg')){const b=s.viewBox.baseVal;for(const t of s.querySelectorAll('text')){const r=t.getBBox();if(r.x<-1||r.x+r.width>b.width+1||r.y+r.height>b.height+3)o.push(t.textContent.slice(0,40))}}return o}")
            g.pdf(path=str(OUT), prefer_css_page_size=True, print_background=True, outline=True, tagged=True)
            d = pymupdf.open(OUT); toc = d.get_toc(); n = len(d); d.close(); new = {}; names = {Path(f).name: f for f in first}
            for lv, t, pg in toc:
                t = t.strip()
                for c, ti, _ in chs:
                    if t.replace(" ", "") == f"{c}{ti}".replace(" ", ""): new[c] = pg
                if t in names: new.setdefault(names[t], pg)
            print("pass", k + 1, n, "pages", round(time.time() - t0), "s; text outside drawings:", wide)
            if new == pages: break
            pages = new
        b.close()
    lost = [c for c, *_ in chs if c not in pages] + [f for f in first if f not in pages]; print("without a page number:", lost)
    d = pymupdf.open(OUT); d.set_metadata({"title": "Vishwa Rover code guide", "author": "Vishwa Rover team, Group 04", "subject": "Architecture and every source file explained"}); d.save(OUT.with_suffix(".tmp.pdf"), garbage=3, deflate=True); d.close(); OUT.with_suffix(".tmp.pdf").replace(OUT)
    print(len(ALL), "files", sum(ALL.values()), "lines", groups(), "MB", round(OUT.stat().st_size / 1e6, 1))
main()
