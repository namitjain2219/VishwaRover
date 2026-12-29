"""parts/*.md + the texts of the code guide + the project's real code -> the team book.
Run from the project folder (vishwa-rover-mapping):  python <this file> <out.pdf>"""
import html, re, sys, time
from pathlib import Path
sys.dont_write_bytecode = True
import pymupdf
from markdown_it import MarkdownIt
from pygments import lex
from pygments.lexers import get_lexer_by_name
from pygments.token import Comment, Keyword, Name, Number, String
H = Path(__file__).resolve().parent; G = H.parents[1] / "Code_Guide_29Dec2026/_build"; sys.path.insert(0, str(H))
import figs_team as N
QUICK = "--quick" in sys.argv; OUT = Path(sys.argv[1]).resolve(); V = Path.cwd(); IMG = Path("D:/VishwaRover-data/explained_pdf_source/img"); esc = html.escape; O = N.OLD
LX = {".py": "python", ".h": "cpp", ".ino": "cpp", ".js": "js", ".css": "css", ".html": "html", ".yaml": "yaml", ".bat": "bat"}
LN = {".py": "Python", ".h": "C++", ".ino": "C++", ".js": "JavaScript", ".css": "CSS", ".html": "HTML", ".yaml": "YAML", ".bat": "Batch"}
NOIP = lambda s: re.sub(r"\b(?!127\.0\.0\.1\b)\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", "<address hidden>", s)
FW = "firmware/rover_esp32/"
P = {1: [FW + x for x in "rover_esp32.ino config.h bootlog.h wheels.h motors.h turn.h straight.h".split()] + "START.bat start.py open_dashboard.py config.yaml secrets_example.yaml common/config.py sensors/rover_link.py sensors/drive_keyboard.py dashboard/server.py".split() + ["dashboard/static/" + x for x in "index.html main.js flat.js solid.js terrain.js tokens.css app.css".split()] + ["tests/test_rover_link_udp.py", "tests/test_dashboard_browser.py"],
 2: [FW + x for x in "ultrasonic.h safety.h soft_i2c.h wheel_sensor.h odometry.h autonomy.h comms.h net.h extras.h lcd.h secrets_example.h".split()] + "sensors/ultrasonic_monitor.py sensors/auto_explore.py dashboard/hub.py dashboard/simulator.py tests/test_dashboard.py".split(),
 3: "capture/camera.py capture/stereo_pair.py capture/sync_test.py capture/record_run.py capture/preview.py capture/sim.py calibration/boards.py calibration/make_board.py calibration/capture_pairs.py calibration/calibrate.py calibration/stereo_model.py calibration/check_rectify.py calibration/synthetic.py dashboard/video.py tests/test_calibration.py tests/test_capture.py".split(),
 4: "depth/stereo_depth.py depth/tune_sgbm.py depth/benchmark.py depth/ultrasonic_check.py depth/obstacles.py common/geometry.py mapping/build_map.py mapping/run_loader.py mapping/cloud.py mapping/visual_odometry.py mapping/icp.py mapping/trust.py mapping/loop_closure.py mapping/tsdf.py mapping/floorplan.py mapping/navigator.py mapping/view_map.py mapping/evaluate.py mapping/change_detect.py mapping/rtabmap_export.py mapping/rtabmap_run.py simworld/room.py simworld/make_run.py dashboard/jobs.py dashboard/library.py tests/test_depth.py tests/test_mapping.py tests/test_navigator.py".split()}
DIRS = "firmware/rover_esp32 common sensors capture calibration depth mapping dashboard dashboard/static simworld tests".split()
ALL = {p.relative_to(V).as_posix(): len(p.read_text(encoding="utf-8").splitlines()) for d in ["."] + DIRS for p in sorted((V / d).glob("*")) if p.suffix in LX and p.name not in ("secrets.h", "secrets.yaml", "__init__.py")}
given = [f for k in P for f in P[k]]; assert sorted(given) == sorted(ALL), set(given) ^ set(ALL)
PART = {f: k for k in P for f in P[k]}; lang = lambda f: LN[Path(f).suffix]; key = lambda f: f.replace("/", "-")
TI = {1: "Body, motors and the driver's page", 2: "Sensors, safety and driving by itself", 3: "Cameras and calibration", 4: "Depth, 3D map and floor plan"}

def code_html(text, lg, first=None, cls="code"):
    k = lambda t: "cm" if t in Comment else "st" if t in String else "nu" if t in Number else "kw" if t in Keyword else "fn" if t in Name.Function or t in Name.Class else ""
    if cls == "full": k = lambda t: "cm" if t in Comment or t in String.Doc else "kw" if t in Keyword else "fn" if t in Name.Function or t in Name.Class else ""
    rows, cur = [], ""
    for tok, val in lex(text, get_lexer_by_name(lg, stripnl=False, ensurenl=False)):
        for i, bit in enumerate(val.split("\n")):
            if i: rows.append(cur); cur = ""
            c = k(tok); cur += f'<i class="{c}">{esc(bit)}</i>' if c and bit.strip() else esc(bit)
    rows.append(cur); ind = lambda r: len(re.match(r" *", re.sub(r"<[^>]+>", "", r))[0])
    if cls == "full": return '<div class="full">' + "".join(f'<div data-n="{first + j}" style="padding-left:{ind(r) + 7}ch;text-indent:-{ind(r) + 2}ch">{r or " "}</div>' for j, r in enumerate(rows)) + "</div>"
    return '<div class="code">' + "".join('<div class="l">' + (f'<span class="n">{first + j}</span>' if first else "") + f'<code style="padding-left:{ind(r) + 2}ch;text-indent:-{ind(r) + 2}ch">{r or " "}</code></div>' for j, r in enumerate(rows)) + "</div>"
used = set()
def snip(m):
    path, mark, n = m[1], m[2].strip(), int(m[3]); assert "secrets" not in path
    if (path, mark) in used: return "\n*These lines are printed above, in \"How the code does it\".*\n"
    used.add((path, mark)); ls = (V / path).read_text(encoding="utf-8").splitlines(); hit = [i for i, l in enumerate(ls) if mark in l]; assert hit, (path, mark)
    a = hit[0]; part = ls[a:a + n]; ind = min(len(l) - len(l.lstrip()) for l in part if l.strip())
    return f'\n<figure class="snip"><div class="src"><b>{esc(path)}</b>, {"line " + str(a + 1) if n == 1 else f"lines {a + 1} to {a + n}"}</div>{code_html(NOIP(chr(10).join(l[ind:].rstrip() for l in part)), LX[Path(path).suffix], a + 1)}</figure>\n'.replace("\n\n", "\n")

FIG = {"arch": (N.arch, "The whole system on one page. Orange is C++, blue is Python, grey runs in the browser."), "team": (N.team, "The four parts and what they hand to each other."), "key": (N.key, "The way of one key press, from the keyboard to the wheels."), "pwm": (O["pwm"], "Three speeds. The pin switches on and off 1000 times a second."),
 "wheels": (O["wheels"], "The four wheels from above, front is up."), "power": (N.power, "The way of the power on our rover."), "pins1": (N.pins1, "The pins of Part 1, from <code>config.h</code>. Power and ground are left out."), "pins2": (N.pins2, "The pins of Part 2, from <code>config.h</code>. The arrow shows who sends."), "stages": (N.stages, "What every drive command has to pass through in <code>driveMotors()</code>."),
 "screen": (lambda: N.screen((IMG / "d_live.jpg").as_uri()), "The page with the simulated rover. This is not a picture of a real drive."), "fw": (N.fw, "The files of the rover program. Higher rows use lower rows. Move, Basics and the main file belong to Part 1, the rest to Part 2."), "loop": (O["loop"], "The two speeds of the rover program."),
 "echo": (O["echo"], "One measurement with a box 20 cm away."), "filter": (O["filter"], "Orange: what the sensor says. Blue: what the rover believes. Example values."), "zones": (O["zones"], "The zones in front of the sensor, and the factor from <code>forwardScale()</code>."), "axes": (O["axes"].replace("In the text: heading 90° and 10 cm", "Example: at heading 90°, 10 cm").replace("forwards changes only y.", "forwards change only y."), "The rover's position seen from above."),
 "estimate": (O["estimate"], "Example with made-up speeds. After the second pass the guess is already closer."), "modes": (O["modes"], "The four modes and what leads from one to the next."), "scan": (O["scan"], "Left: the five states of the explorer. Right: one look around and its choice (example)."), "crumbs": (O["crumbs"], "The breadcrumb trail seen from above."),
 "dog": (O["dog"], "What happens after the laptop crashes in the middle of a drive."), "limits": (O["limits"], "The longest time the wheels can go on turning before a safety layer stops them, as set in the code."), "server": (O["server"], "The parts of the page's program and who talks to whom."),
 "heights": (N.heights, "Two phones side by side. Their lenses sit in a corner, so one can be higher."), "clocks": (O["clocks"], "Simulation. Each dot is one picture. The smallest delay is the fixed part."), "led": (O["led"], "One flash, seen late by both cameras. These are the delays built into the simulator. The real phones have not been measured yet."), "shoot": (O["shoot"], "One step of a recording. Times are approximate."), "nine": (O["nine"], "The board should be photographed everywhere in the picture, near and far, and tilted."),
 "files": (N.files, "Blue: programs. Sand: the files they leave behind."), "pipe": (O["pipe"], "From photos to a finished map."), "triangle": (N.triangle, "Why two cameras can measure. The near box is at very different places in the two pictures, the far box at almost the same place."), "curve": (O["curve"], "Jump and distance, for the cameras of the simulator."), "frames": (O["frames"], "Two positions, one after the other."), "trust": (O["trust"], "Simulation, run of 8 December. The mark of every photo pair."),
 "path": (O["path"], "Simulation, run of 8 December. The wheels alone end 30 cm away from the true place."), "plan": (O["plan"], "Simulation. The floor plan and the area where the rover may drive."), "engines": (O["engines"], "Simulation, run of 8 December. Our program compared with the wheels alone and with the free program RTAB-Map.")}
FIG = {k: (m() if callable(m) else m, c) for k, (m, c) in FIG.items()}; PH = {k: (m(), c) for k, (m, c) in N.PH.items()}
num = 0
def fig(mk, cap):
    global num; num += 1; return f'\n<figure>{mk}<figcaption><b>Figure {num}</b> {cap}</figcaption></figure>\n'
def fg(m):
    if m[1] in used: return ""
    used.add(m[1]); return fig(*FIG[m[1]])

# ---- texts of the code guide
def fix(s):
    for a, b in (("chapters 2 and 3", "\"Start here\""), ("shown in chapter 2", "shown in the drawing of the loop below"), ("(chapter 3)", "(see Part 2)"), ("from chapter 3", "from Part 2"), ("(chapter 9)", "(Part 2)"), ("in this chapter", "in the rover program"), ("see chapter 2", "see \"Start here\"")): s = s.replace(a, b)
    assert not re.search(r"chapter \d", s), re.findall(r".{40}chapter \d", s); return s
SRC = {p.stem: p.read_text(encoding="utf-8") for p in (G / "chapters").glob("*.md")}
BLOCK = {m[1]: m[2].strip() for t in SRC.values() for m in re.finditer(r"^## file: (\S+)\n(.*?)(?=^## |^# |\Z)", t, re.M | re.S)}
BLOCK[FW + "config.h"] = BLOCK[FW + "config.h"].replace("@fig wiring\n", "")
BLOCK[FW + "rover_esp32.ino"] += "\n\n@fig loop\n\n@@ firmware/rover_esp32/rover_esp32.ino :: if (now - lastControlMs >= CONTROL_TICK_MS) { :: 12"; BLOCK["dashboard/server.py"] += "\n\n@fig server"
def guide(m):
    t = SRC[m[1]]; q = re.search(rf"^## {re.escape(m[2].strip())}\n(.*?)(?=^## |\Z)", t, re.M | re.S); assert q, m[2]
    return f"### {m[2].strip()}\n\n{fix(q[1]).strip()}\n"
SH = {}
for l in (H / "shows.txt").read_text(encoding="utf-8").splitlines():
    if l and l[0] != "#": f, a, b, c = [x.strip() for x in l.split(" | ")]; SH[f if "/" in f or f in ALL else FW + f] = (a, b, c)
miss = [f for f in ALL if not f.startswith("tests/") and (f not in SH or f not in BLOCK)]; assert not miss, miss
T_ = {}
if (H / "out/proofs.txt").exists():
    for l in (H / "out/proofs.txt").read_text(encoding="utf-8").splitlines():
        q = l.split("|")
        if len(q) > 5: assert q[3] == "exit=0", l; T_[q[0]] = (q[4], int(re.search(r"(\d+) passed", q[5])[1]))
md = MarkdownIt("commonmark", {"html": True}).enable("table"); inl = md.renderInline
TW = {"test_calibration": "board search, lens numbers, health check", "test_capture": "camera timing, reconnecting, pairs, LED test, recording", "test_dashboard": "the safety rules of the guard, server, cameras, jobs", "test_dashboard_browser": "the real page in a real browser: driving, STOP, lost link", "test_depth": "distances against the truth, blank walls", "test_mapping": "map, trust, floor plan, change detection", "test_navigator": "routes home and around walls", "test_rover_link_udp": "Wi-Fi link on Windows"}
ntest = lambda f: len(re.findall(r"^def test_", (V / f).read_text(encoding="utf-8"), re.M))
def files(m, pages):
    k = int(m[1]); out = []
    for f in P[k]:
        if f.startswith("tests/"): continue
        a, b, c = SH[f]
        if f in T_ and "pytest" in a: b += f" (it took {T_[f][0].replace('s', ' s')} on our busy laptop)"; assert "passed" not in b or f"{T_[f][1]} passed" in b, (f, b, T_[f])
        a = re.sub(r"^rover", "**With the rover**", a)
        out.append(f'\n<div class="file"><h2 id="{key(f)}">{Path(f).name}</h2><span class="lang">{f.rsplit("/", 1)[0] + "/, " if "/" in f else ""}{lang(f)}, {ALL[f]} lines, <a href="#full-{key(f)}">complete on page {pages.get("full:" + f, 0)}</a></span></div>\n\n{fix(BLOCK[f])}\n\n<table class="show"><tr><th>Show it</th><td>{inl(a)}</td></tr><tr><th>You see</th><td>{inl(b)}</td></tr><tr><th>Say</th><td>{inl(c)}</td></tr></table>\n')
    ts = [f for f in P[k] if f.startswith("tests/")]
    out.append("\n### The tests of this part\n\n| File | Tests | What they check | Command |\n|---|---|---|---|\n" + "".join(f"| `{Path(f).name}` | {ntest(f)} | {TW[Path(f).stem]} | `python -m pytest {f}` |\n" for f in ts))
    return "\n".join(out)
def split(pages):
    comp = {1: "chassis, 4 motors, 4 servos, motor driver, battery, circuit board, laptop page", 2: "distance sensor, motion sensor, wheel magnet, LED, display, Wi-Fi", 3: "two phones, holder, chessboard, LED test", 4: "laptop, test room in the computer"}; hard = {1: "easy to middle", 2: "middle", 3: "middle", 4: "middle to hard, no hardware"}
    t = "| | Components | Files | Lines | Difficulty | Pages |\n|---|---|---|---|---|---|\n"
    for k in P: t += f"| **Part {k}** {TI[k]} | {comp[k]} | {len(P[k])} | {sum(ALL[f] for f in P[k]):,} | {hard[k]} | {pages.get(k, 0)} to {pages.get(k + 1, 1) - 1} |\n"
    return t + f"\nTogether these are all {len(ALL)} files with {sum(ALL.values()):,} lines of our own code, tests and settings included. The last column is what each speaker has to read, or print."
def tests():
    t = "| File | Tests | What they check |\n|---|---|---|\n" + "".join(f"| `{Path(f).name}` | {ntest(f)} | {TW[Path(f).stem]} |\n" for f in ALL if f.startswith("tests/"))
    return t + "\n" + (G / "test_result.txt").read_text(encoding="utf-8").strip()
def pic(path, cap): assert path.exists(), path; return fig(f'<img src="{path.as_uri()}">', esc(cap.strip()))
def outp(m):
    ls = (H / f"out/{m[1]}.txt").read_text(encoding="utf-8").splitlines(); a, b = int(m[2]), int(m[3]); ls = [x for x in ls if "true x" in x][-5:] if m[1] == "makerun" else ls; part = ls[a - 1:b]
    return "\n```\n" + "\n".join(x.rstrip()[:118] for x in part) + "\n```\n"

def chapter(c, s, pages):
    title = re.match(r"# (.+)", s)[1]; s = s[s.index("\n") + 1:]
    s = s.replace("{{split}}", split(pages)).replace("{{tests}}", tests()).replace("{{glossary}}", SRC["14"].split("## Short glossary")[1].strip())
    s = re.sub(r"^@guide (\d+) :: (.+)$", guide, s, flags=re.M); s = re.sub(r"^@files (\d)$", lambda m: files(m, pages), s, flags=re.M)
    s = re.sub(r"^@block\n(.*?)\n@end$", r"```\n\1\n```", s, flags=re.M | re.S); s = re.sub(r"^@out (\w+) (-?\d+) (-?\d+)$", outp, s, flags=re.M)
    s = re.sub(r"^@(photo|fig|img|shot) (\S+)(?: \| (.+))?$", lambda m: fig(*PH[m[2]]) if m[1] == "photo" else fg((0, m[2])) if m[1] == "fig" else pic((IMG if m[1] == "img" else H / "img") / m[2], m[3]), s, flags=re.M)
    s = re.sub(r"^@@ (\S+) :: (.+?) :: (\d+)$", snip, s, flags=re.M); assert not re.search(r"^@\w", s, re.M), re.findall(r"^@.+", s, re.M)
    out = md.render(NOIP(s)); out = re.sub(r'<pre><code(?: class="language-(\w+)")?>(.*?)</code></pre>', lambda m: code_html(html.unescape(m[2]).rstrip("\n"), m[1] or "text"), out, flags=re.S)
    subs = []
    def h2(m): i = f"c{c}-{len(subs)}"; subs.append((i, html.unescape(re.sub("<[^>]+>", "", m[1])))); return f'<h2 id="{i}">{m[1]}</h2>'
    out = re.sub(r"<h2>(.*?)</h2>", h2, out)
    return c, title, re.sub(r"<table>.*?</table>", lambda m: m[0].replace("<table>", '<table class="keep">') if m[0].count("<tr>") <= 9 else m[0], out, flags=re.S), subs

FULL = {}
def full(k):
    if k not in FULL: FULL[k] = "".join(f'<h2 class="fh" id="full-{key(f)}">{esc(f.replace(FW, ""))} <span>complete, {lang(f)}, {ALL[f]} lines</span></h2>' + code_html(NOIP((V / f).read_text(encoding="utf-8").rstrip("\n").expandtabs(4)), LX[Path(f).suffix], 1, "full") for f in P[k])
    return FULL[k]
def build(pages):
    global num; num = 0; used.clear(); chs = []
    for p in sorted((H / "parts").glob("*.md")):
        for s in re.split(r"(?m)^(?=# )", p.read_text(encoding="utf-8")):
            if s.strip(): chs.append(chapter(len(chs), s.strip() + "\n", pages))
    left = [k for k in FIG if k not in used]; assert not left, f"unused drawings {left}"
    rows = "".join(f'<tr><td><a href="#{key(f) if f in SH else "full-" + key(f)}">{esc(f.replace(FW, ""))}</a></td><td>{PART[f]}</td><td>{lang(f)}</td><td>{ALL[f]}</td><td>{pages.get(f, "")}</td><td>{pages.get("full:" + f, 0)}</td></tr>' for f in sorted(ALL, key=lambda f: Path(f).name.lower()))
    n = len(chs); chs.append((n, "Find a file fast", "<p>If a judge says a file name, look here. The first page number is the explanation, the second is the complete code. Files are sorted by name.</p>" + f'<table class="idx"><thead><tr><th>File</th><th>Part</th><th>Language</th><th>Lines</th><th>Explained</th><th>Code</th></tr></thead><tbody>{rows}</tbody></table>', []))
    toc = ""
    for c, t, _, subs in chs:
        toc += f'<a class="row" href="#ch{c}"><span>{esc(t)}</span><span class="p">{pages.get(c, 0)}</span></a>'
        if 1 <= c <= 4: toc += '<div class="sub">' + "".join(f'<a href="#{i}">{esc(x)} <b>{pages.get(i, 0)}</b></a>' for i, x in subs if x != "Your files") + "</div>"
    toc += "".join(f'<a class="row" href="#full{k}"><span>Complete code of Part {k}</span><span class="p">{pages.get(f"F{k}", 0)}</span></a>' for k in P)
    body = "".join(f'<section class="chapter"><h1 id="ch{c}">{esc(t)}</h1>{o}</section>' for c, t, o, _ in chs)
    body += "".join(f'<section class="codes"><h1 id="full{k}">Complete code of Part {k}</h1><p>Printed from the project files on 30 December 2026. Network addresses are hidden. The numbers on the left are the line numbers.</p>{"" if QUICK else full(k)}</section>' for k in P)
    cover = f'<section class="cover" style="background-image:url({(IMG / "cover_terrain.jpg").as_uri()})"><p class="title">Team<br>book</p><p class="sub">Vishwa Rover in four parts:<br>the components, the code, how it works,<br>and how to show it to a judge.</p><p class="date">30 December 2026<br>Group 04, CS-F, VIT Pune</p></section>'
    return f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Vishwa Rover team book</title><style>{(G / "book.css").read_text(encoding="utf-8").replace("Vishwa Rover code guide", "Vishwa Rover team book")}{(H / "team.css").read_text(encoding="utf-8")}</style></head><body>{cover}<section class="contents"><h1>Contents</h1>{toc}</section>{body}</body></html>', chs

def main():
    from playwright.sync_api import sync_playwright
    tmp = H / "book.html"; pages = {}; norm = lambda s: re.sub(r"\s", "", s)
    with sync_playwright() as p:
        for k in range(4):
            b = p.chromium.launch(channel="msedge", headless=True); g = b.new_page(); g.set_default_timeout(280000)      # a fresh browser each time: it needs much memory
            t0 = time.time(); doc, chs = build(pages); tmp.write_text(doc, encoding="utf-8"); g.goto(tmp.as_uri()); g.evaluate("()=>document.fonts.ready")
            wide = g.evaluate("()=>{const o=[];for(const s of document.querySelectorAll('svg')){const b=s.viewBox.baseVal;if(s.querySelector('image'))continue;for(const t of s.querySelectorAll('text')){const r=t.getBBox();if(r.x<-1||r.x+r.width>b.width+1||r.y+r.height>b.height+3)o.push(t.textContent.slice(0,40))}}return o}")
            g.pdf(path=str(OUT), prefer_css_page_size=True, print_background=True, outline=True, tagged=True); b.close()
            d = pymupdf.open(OUT); toc = d.get_toc(); n = len(d); d.close(); new = {}; cur = None; names = {}
            for f in ALL: names.setdefault(Path(f).name, f)
            for lv, t, pg in toc:
                t = norm(t); ch = [c for c, ti, *_ in chs if norm(ti) == t]; q = re.match(r"CompletecodeofPart(\d)", t)
                if q: new["F" + q[1]] = pg; cur = "F"; continue
                if ch and ch[0] not in new: cur = ch[0]; new[cur] = pg; continue
                if cur == "F":
                    for f in ALL:
                        if t.startswith(norm(f.replace(FW, "")) + "complete"): new["full:" + f] = pg
                    continue
                for i, x in ([] if cur is None else chs[cur][3]):
                    if norm(x) == t: new.setdefault(i, pg)
                if isinstance(cur, int) and 1 <= cur <= 4:
                    for f in P[cur]:
                        if Path(f).name == t: new[f] = pg
            print("pass", k + 1, n, "pages", round(time.time() - t0), "s; text outside drawings:", wide, flush=True)
            if new == pages or QUICK and k: break
            pages = new
    lost = [f for f in ALL if "full:" + f not in pages or (f in SH and f not in pages)] + [c for c, *_ in chs if c not in pages]; print("without a page number:", lost)
    d = pymupdf.open(OUT); d.set_metadata({"title": "Vishwa Rover team book", "author": "Vishwa Rover team, Group 04", "subject": "The project in four parts: components, code, demonstrations"}); d.save(OUT.with_suffix(".tmp.pdf"), garbage=3, deflate=True); d.close(); OUT.with_suffix(".tmp.pdf").replace(OUT)
    print({k: (len(P[k]), sum(ALL[f] for f in P[k])) for k in P}, len(ALL), sum(ALL.values()), "MB", round(OUT.stat().st_size / 1e6, 1))
main()
