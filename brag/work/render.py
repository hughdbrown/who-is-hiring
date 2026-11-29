"""Render the who-is-hiring brag videos.

usage: uv run --with pillow --with numpy brag/work/render.py <archive|rust-trend|rust-timeline> [--still t ...]

Every frame is a pure function of time. Frames are piped straight into ffmpeg; the
soundtrack is synthesized on the same 120 BPM grid (cuts land on beats).
"""
import json
import math
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, FPS, DUR = 1920, 1080, 30, 20.0
BPM = 120
BEAT = 60 / BPM
HERE = Path(__file__).resolve().parent
D = json.loads((HERE / "data.json").read_text())

BG = (246, 246, 239)          # HN page beige
ORANGE = (255, 102, 0)        # HN orange
INK = (24, 24, 24)
GRAY = (130, 130, 130)
LIGHT = (222, 222, 212)
TERM = (30, 30, 32)
TTXT = (232, 232, 226)
TDIM = (128, 128, 128)
TGRN = (150, 205, 120)

_fonts = {}


def font(kind, size):
    key = (kind, size)
    if key not in _fonts:
        path, idx = {
            "bold": ("/System/Library/Fonts/HelveticaNeue.ttc", 1),
            "med": ("/System/Library/Fonts/HelveticaNeue.ttc", 10),
            "reg": ("/System/Library/Fonts/HelveticaNeue.ttc", 0),
            "mono": ("/System/Library/Fonts/Menlo.ttc", 0),
            "monob": ("/System/Library/Fonts/Menlo.ttc", 1),
            "verdb": ("/System/Library/Fonts/Supplemental/Verdana Bold.ttf", 0),
            "verd": ("/System/Library/Fonts/Supplemental/Verdana.ttf", 0),
        }[kind]
        _fonts[key] = ImageFont.truetype(path, size, index=idx)
    return _fonts[key]


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease(x):
    x = clamp(x)
    return 1 - (1 - x) ** 3


def prog(t, a, b):
    return clamp((t - a) / (b - a)) if b > a else float(t >= a)


def typed(s, lt, t0, cps=30):
    return s[: int(clamp((lt - t0) * cps, 0, len(s)))]


class Frame:
    def __init__(self, t):
        self.t = t
        self.img = Image.new("RGB", (W, H), BG)
        self.d = ImageDraw.Draw(self.img)
        self.sa = 1.0   # scene alpha
        self.dy = 0     # scene slide

    def _blit(self, box, painter, alpha):
        a = alpha * self.sa
        if a <= 0.003:
            return
        if a >= 0.997:
            painter(self.d, 0, self.dy)
            return
        x0, y0, x1, y1 = [int(v) for v in box]
        layer = Image.new("RGBA", (max(1, x1 - x0), max(1, y1 - y0)), (0, 0, 0, 0))
        painter(ImageDraw.Draw(layer), -x0, -y0)
        layer.putalpha(layer.getchannel("A").point(lambda v: int(v * a)))
        self.img.paste(layer, (x0, y0 + self.dy), layer)

    def text(self, xy, s, f, fill, alpha=1.0, anchor="la"):
        if not s:
            return
        x, y = xy
        bx = f.getbbox(s, anchor=anchor)
        box = (x + bx[0] - 4, y + bx[1] - 4, x + bx[2] + 4, y + bx[3] + 4)

        def paint(d, ox, oy):
            d.text((x + ox, y + oy), s, font=f, fill=fill, anchor=anchor)
        self._blit(box, paint, alpha)

    def rect(self, box, fill, r=0, alpha=1.0, outline=None, width=1):
        def paint(d, ox, oy):
            d.rounded_rectangle((box[0] + ox, box[1] + oy, box[2] + ox, box[3] + oy), r, fill=fill,
                                outline=outline, width=width)
        self._blit((box[0] - 2, box[1] - 2, box[2] + 2, box[3] + 2), paint, alpha)

    def width(self, s, f):
        return f.getlength(s)


# ---------- shared pieces ----------

def chrome(F, label):
    """HN-orange top bar: the project's identity in every scene (never fades)."""
    sa, dy = F.sa, F.dy
    F.sa, F.dy = 1.0, 0
    F.rect((0, 0, W, 64), ORANGE)
    F.text((48, 32), "who-is-hiring", font("verdb", 26), (0, 0, 0), anchor="lm")
    F.text((48 + F.width("who-is-hiring", font("verdb", 26)) + 24, 32), label, font("verd", 22), (40, 20, 0),
           anchor="lm")
    F.sa, F.dy = sa, dy


def terminal(F, box, title, lines, alpha=1.0, size=26, cursor=True):
    """lines: list of (text, color)."""
    x0, y0, x1, y1 = box
    F.rect(box, TERM, r=18, alpha=alpha)
    for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        F.rect((x0 + 28 + i * 30, y0 + 24, x0 + 44 + i * 30, y0 + 40), c, r=8, alpha=alpha)
    F.text(((x0 + x1) / 2, y0 + 32), title, font("mono", 20), TDIM, alpha=alpha, anchor="mm")
    f = font("mono", size)
    lh = int(size * 1.45)
    maxw = x1 - x0 - 72
    y = y0 + 76
    for i, (s, col) in enumerate(lines):
        while s and f.getlength(s) > maxw:
            s = s[:-1]
        F.text((x0 + 36, y), s, f, col, alpha=alpha)
        if cursor and i == len(lines) - 1 and (F.t / BEAT) % 1 < 0.5:
            cx = x0 + 36 + f.getlength(s) + 4
            F.rect((cx, y + 2, cx + size * 0.6, y + size + 4), TTXT, alpha=alpha)
        y += lh


def headline(F, lt, lines, y, t0=0.0, step=0.35, size=96, color=INK, x=None, kind="bold"):
    """Lines slide up and fade in one by one, then hold."""
    f = font(kind, size)
    for i, s in enumerate(lines):
        p = ease(prog(lt, t0 + i * step, t0 + i * step + 0.45))
        c = color[i] if isinstance(color, list) else color
        xx = x if x is not None else W / 2
        anchor = "la" if x is not None else "ma"
        F.text((xx, y + i * size * 1.18 + (1 - p) * 40), s, f, c, alpha=p, anchor=anchor)


def caption(F, lt, s, y=128, t0=0.0):
    p = ease(prog(lt, t0, t0 + 0.4))
    F.text((W / 2, y + (1 - p) * 20), s, font("med", 40), GRAY, alpha=p, anchor="ma")


def step_tag(F, lt, n, s, y=110):
    p = ease(prog(lt, 0, 0.4))
    f = font("bold", 44)
    tag = f"{n}"
    F.rect((W / 2 - 40 - F.width(s, f) / 2 - 20, y, W / 2 - F.width(s, f) / 2 - 20 + 20, y + 64), ORANGE, r=32,
           alpha=p)
    F.text((W / 2 - F.width(s, f) / 2 - 30, y + 32), tag, f, (255, 255, 255), alpha=p, anchor="mm")
    F.text((W / 2 + 10, y + 32), s, f, INK, alpha=p, anchor="mm")


def outro(F, lt, cmd, sub):
    p = ease(prog(lt, 0, 0.4))
    F.text((W / 2, 400 + (1 - p) * 30), "who-is-hiring", font("verdb", 120), INK, alpha=p, anchor="mm")
    p2 = ease(prog(lt, 0.25, 0.65))
    f = font("monob", 40)
    w = F.width(cmd, f)
    F.rect((W / 2 - w / 2 - 36, 520, W / 2 + w / 2 + 36, 600), TERM, r=40, alpha=p2)
    F.text((W / 2, 560), cmd, f, TTXT, alpha=p2, anchor="mm")
    p3 = ease(prog(lt, 0.5, 0.9))
    F.text((W / 2, 680), sub, font("med", 40), GRAY, alpha=p3, anchor="mm")


def fmt(n):
    return f"{n:,}"


SERIES = D["series"]
TOTAL = D["jobs_total"]
NMONTHS = len(SERIES)


def year_share(y):
    rows = [s for s in SERIES if s["date"].startswith(y)]
    return sum(r["rust"] for r in rows) / sum(r["total"] for r in rows), sum(r["total"] for r in rows) / len(rows)


# ---------- video 1: the archive ----------

def a_hook(F, lt):
    F.text((W / 2, 370), "Ask HN: Who is hiring?", font("verd", 44), GRAY, anchor="ma")
    headline(F, lt + 0.6, ["Every thread since 2019.", "On your disk."], 490, size=110,
             color=[INK, ORANGE])


def a_download(F, lt):
    step_tag(F, lt, 1, "Download every thread as JSON")
    cmd = typed("./hn_who_is_hiring.py", lt, 0.3)
    lines = [("$ " + cmd, TTXT)]
    n = int(clamp((lt - 1.2) / 2.4) * len(D["listings"]))
    out = [(f"{x['date']}: {x['n']} listings", TGRN) for x in D["listings"][:n]]
    lines += out[-16:]
    terminal(F, (140, 220, 1100, 1000), "~/who-is-hiring", lines)
    total = sum(x["n"] for x in D["listings"][:n])
    p = ease(prog(lt, 1.2, 1.6))
    F.text((1460, 470), fmt(total), font("bold", 130), INK, alpha=p, anchor="mm")
    F.text((1460, 570), "job posts", font("med", 48), GRAY, alpha=p, anchor="mm")
    F.text((1460, 700), f"{n} months", font("bold", 64), ORANGE, alpha=p, anchor="mm")


def a_flatten(F, lt):
    step_tag(F, lt, 2, "Flatten it: one job per line")
    p = ease(prog(lt, 0.2, 0.6))
    F.rect((140, 230, 1780, 560), (255, 255, 255), r=18, alpha=p, outline=LIGHT, width=2)
    F.text((176, 256), "hacker-news-2019-01-01.json  ·  children[12].text", font("mono", 22), GRAY, alpha=p)
    html = D["sample_html"].replace("\n", " ")
    f = font("mono", 25)
    per = int(1580 // f.getlength("M"))  # monospace: fixed chars per line
    for k in range(6):
        F.text((176, 300 + k * 38), html[k * per:(k + 1) * per], f, (60, 60, 60), alpha=p)
    pa = ease(prog(lt, 1.1, 1.5))
    F.text((W / 2, 610 + (1 - pa) * -20), "↓", font("monob", 72), ORANGE, alpha=pa, anchor="mm")
    cmd = typed("./preprocess-who-is-hiring.py", lt, 1.4, cps=40)
    lines = [("$ " + cmd, TTXT)]
    if lt > 2.3:
        lines.append(("2019-01-01: 768 listings", TGRN))
    pt = ease(prog(lt, 1.3, 1.6))
    terminal(F, (140, 670, 1780, 860), "~/who-is-hiring", lines, alpha=pt, cursor=lt < 2.3)
    pl = ease(prog(lt, 2.6, 3.0))
    flat = D["sample_flat"].replace("\t", " ⇥ ")
    fm = font("mono", 25)
    s = flat
    while fm.getlength(s) > 1640:
        s = s[:-1]
    F.text((140, 900), "hacker-news-2019-01-01.txt", font("mono", 22), GRAY, alpha=pl)
    F.text((140, 940), s + "…", fm, INK, alpha=pl)


def a_stats(F, lt):
    items = [(str(NMONTHS), "monthly threads"), (fmt(TOTAL), "job posts"), ("1", "line per job")]
    for i, (big, small) in enumerate(items):
        p = ease(prog(lt, i * 0.5, i * 0.5 + 0.45))
        x = 380 + i * 580
        F.text((x, 330 + (1 - p) * 40), big, font("bold", 150), ORANGE if i == 1 else INK, alpha=p, anchor="ma")
        F.text((x, 510 + (1 - p) * 40), small, font("med", 44), GRAY, alpha=p, anchor="ma")
    p = ease(prog(lt, 1.5, 1.9))
    F.text((W / 2, 720 + (1 - p) * 20), "Plain text. Bring grep, awk and sort.", font("bold", 64), INK, alpha=p,
           anchor="ma")


def a_outro(F, lt):
    outro(F, lt, "./run_all.sh", "Download. Flatten. Search.")


# ---------- video 2: rust trend ----------

def r_hook(F, lt):
    F.text((W / 2, 370), "Ask HN: Who is hiring?", font("verd", 44), GRAY, anchor="ma")
    headline(F, lt + 0.6, ["Is anyone actually", "hiring for Rust?"], 490, size=120, color=[INK, ORANGE])


def r_extract(F, lt):
    step_tag(F, lt, 1, "Find every post that mentions Rust")
    cmd = typed("./extract-rust-postings.py", lt, 0.3)
    lines = [("$ " + cmd, TTXT)]
    n = int(clamp((lt - 1.2) / 2.4) * len(D["blocks"]))
    out = []
    for b in D["blocks"][:n]:
        out.append((b["header"], TGRN))
        out += [(s, TDIM) for s in b["lines"]]
    lines += out[-15:]
    terminal(F, (140, 210, 1780, 1010), "~/who-is-hiring", lines, size=24)


def r_chart(F, lt):
    p = ease(prog(lt, 0, 0.4))
    F.text((W / 2, 110), "Share of HN job posts that mention Rust", font("bold", 56), INK, alpha=p, anchor="ma")
    x0, x1, yb, ytop = 220, 1720, 900, 300
    top = 0.12
    f = font("med", 28)
    for v in (0, 0.03, 0.06, 0.09, 0.12):
        y = yb - (v / top) * (yb - ytop)
        F.rect((x0, y - 1, x1, y + 1), LIGHT, alpha=p)
        F.text((x0 - 20, y), f"{v * 100:.0f}%", f, GRAY, alpha=p, anchor="rm")
    bw = (x1 - x0) / NMONTHS
    peak = max(range(NMONTHS), key=lambda i: SERIES[i]["share"])
    for i, s in enumerate(SERIES):
        g = ease(prog(lt, 0.4 + i * 0.028, 0.4 + i * 0.028 + 0.35))
        h = (s["share"] / top) * (yb - ytop) * g
        if h > 0.5:
            F.rect((x0 + i * bw + 2, yb - h, x0 + (i + 1) * bw - 2, yb), ORANGE if i == peak else (255, 160, 100),
                   r=3)
        if s["date"].endswith("-01-01"):
            F.text((x0 + i * bw, yb + 22), s["date"][:4], f, GRAY, alpha=p)
    first = SERIES[0]
    pa = ease(prog(lt, 1.0, 1.4))
    F.text((x0 + 10, yb - 0.055 / top * (yb - ytop)), f"{first['share'] * 100:.1f}%",
           font("bold", 48), INK, alpha=pa)
    pb = ease(prog(lt, 3.3, 3.7))
    px = x0 + (peak + 0.5) * bw
    py = yb - SERIES[peak]["share"] / top * (yb - ytop)
    F.text((px, py - 24), f"{SERIES[peak]['share'] * 100:.1f}%", font("bold", 64), ORANGE, alpha=pb, anchor="md")
    F.text((px, py - 100), "May 2025", font("med", 30), GRAY, alpha=pb, anchor="md")


def r_story(F, lt):
    s19, n19 = year_share("2019")
    s25, n25 = year_share("2025")
    headline(F, lt, ["Fewer jobs.", "More of them Rust."], 170, size=104, color=[INK, ORANGE])
    items = [(f"−{(1 - n25 / n19) * 100:.0f}%", "posts per thread, 2019 vs 2025"),
             (f"{s25 / s19:.1f}×", f"Rust share, {s19 * 100:.1f}% to {s25 * 100:.1f}%")]
    for i, (big, small) in enumerate(items):
        p = ease(prog(lt, 0.9 + i * 0.5, 1.35 + i * 0.5))
        x = 560 + i * 800
        F.text((x, 560 + (1 - p) * 40), big, font("bold", 150), INK if i == 0 else ORANGE, alpha=p, anchor="ma")
        F.text((x, 740 + (1 - p) * 40), small, font("med", 40), GRAY, alpha=p, anchor="ma")


def r_outro(F, lt):
    outro(F, lt, "./extract-rust-postings.py", "Swap the regex. Find your stack.")


# ---------- video 3: rust timeline ----------

ROWS = D["rows"][:8]


def t_hook(F, lt):
    F.text((W / 2, 370), "Ask HN: Who is hiring?", font("verd", 44), GRAY, anchor="ma")
    headline(F, lt + 0.6, ["Who keeps hiring", "Rust engineers?"], 490, size=120, color=[INK, ORANGE])


def t_pipe(F, lt):
    step_tag(F, lt, 1, "One row per company, one column per month")
    cmd = typed("./extract-rust-postings.py | ./analyze-data.py", lt, 0.3, cps=40)
    lines = [("$ " + cmd, TTXT)]
    n = int(clamp((lt - 1.6) / 1.6) * len(ROWS))
    lines += [(f"{r['grid']} {r['name']}", TGRN) for r in ROWS[:n]]
    terminal(F, (60, 260, 1860, 720), "~/who-is-hiring", lines, size=20)


def t_heat(F, lt):
    p = ease(prog(lt, 0, 0.4))
    F.text((W / 2, 110), f"Rust job posts, {NMONTHS} monthly threads", font("bold", 56), INK, alpha=p, anchor="ma")
    gx0, gx1 = 720, 1660
    cw = (gx1 - gx0) / NMONTHS
    f = font("med", 26)
    for i, s in enumerate(SERIES):
        if s["date"].endswith("-01-01"):
            F.text((gx0 + i * cw, 210), s["date"][:4], f, GRAY, alpha=p)
    sweep = clamp((lt - 0.6) / 2.6)
    for r, row in enumerate(ROWS):
        y = 260 + r * 86
        pr = ease(prog(lt, 0.2 + r * 0.08, 0.6 + r * 0.08))
        name = row["name"]
        fn = font("bold", 34)
        while fn.getlength(name) > 540:
            name = name[:-1]
        F.text((gx0 - 30, y + 26), name, fn, INK, alpha=pr, anchor="rm")
        cols = int(sweep * NMONTHS)
        on = 0
        for c, ch in enumerate(row["grid"]):
            x = gx0 + c * cw
            if c < cols and ch == "X":
                on += 1
                F.rect((x + 1, y + 4, x + cw - 1, y + 48), ORANGE, r=2)
            else:
                F.rect((x + 1, y + 4, x + cw - 1, y + 48), LIGHT, r=2, alpha=pr)
        F.text((gx1 + 30, y + 26), f"{on}", font("bold", 40), ORANGE if r == 0 else INK, alpha=pr, anchor="lm")
    F.text((gx1 + 30, 225), "months", font("med", 24), GRAY, alpha=p)


def t_spot(F, lt):
    top = ROWS[0]
    p = ease(prog(lt, 0, 0.45))
    F.text((W / 2, 260 + (1 - p) * 40), f"{top['months']} of {NMONTHS}", font("bold", 200), ORANGE, alpha=p,
           anchor="ma")
    headline(F, lt, [f"{top['name']} asked for Rust", "in nearly half of all threads."], 560, t0=0.5, size=76)
    p3 = ease(prog(lt, 1.4, 1.8))
    F.text((W / 2, 800), "Then read every one of those posts.", font("med", 40), GRAY, alpha=p3, anchor="ma")


def t_outro(F, lt):
    outro(F, lt, './extract-rust-postings.py -c "10x Genomics"', "Pick a company. Read its whole history.")


VIDEOS = {
    "archive": {
        "label": "the archive",
        "scenes": [(0, 4, a_hook), (4, 9, a_download), (9, 14, a_flatten), (14, 18, a_stats), (18, 20, a_outro)],
        "poster": 16.8,
        "seed": 0,
    },
    "rust-trend": {
        "label": "the Rust trend",
        "scenes": [(0, 4, r_hook), (4, 8, r_extract), (8, 13.5, r_chart), (13.5, 17, r_story), (17, 20, r_outro)],
        "poster": 12.8,
        "seed": 1,
    },
    "rust-timeline": {
        "label": "who hires Rust",
        "scenes": [(0, 4, t_hook), (4, 8, t_pipe), (8, 14, t_heat), (14, 17, t_spot), (17, 20, t_outro)],
        "poster": 13.2,
        "seed": 2,
    },
}


def render(v, t):
    F = Frame(t)
    for a, b, fn in v["scenes"]:
        if a <= t < b or (t >= DUR and b == DUR):
            lt = t - a
            fin = 1.0 if a == 0 else ease(prog(lt, 0, 0.3))
            fout = 1.0 if b == DUR else 1 - prog(t, b - 0.2, b)
            F.sa = fin * fout
            F.dy = int((1 - fin) * 30)
            fn(F, lt)
            break
    F.sa, F.dy = 1.0, 0
    chrome(F, "· " + v["label"])
    return F.img


# ---------- audio ----------

SR = 44100


def midi(m):
    return 440 * 2 ** ((m - 69) / 12)


def synth(v, typing_windows):
    n = int(SR * DUR)
    out = np.zeros(n)
    t_all = np.arange(n) / SR
    prog_ = [(57, [57, 60, 64]), (53, [53, 57, 60]), (48, [55, 60, 64]), (55, [55, 59, 62])]  # Am F C G
    rng = np.random.default_rng(7 + v["seed"])

    def add(sig, t0, gain):
        i = int(t0 * SR)
        if i >= n:
            return
        sig = sig[: n - i]
        out[i:i + len(sig)] += sig * gain

    def env(length, a, d):
        tt = np.arange(int(length * SR)) / SR
        return np.minimum(tt / a if a > 0 else 1, 1) * np.exp(-tt / d)

    kick_t = np.arange(int(0.4 * SR)) / SR
    kick = np.sin(2 * np.pi * (45 * kick_t + 75 * 0.04 * (1 - np.exp(-kick_t / 0.04)))) * np.exp(-kick_t / 0.12)
    hat = np.diff(rng.standard_normal(int(0.05 * SR) + 1)) * env(0.05, 0, 0.012)
    clap = rng.standard_normal(int(0.2 * SR))
    clap = np.convolve(clap, np.ones(6) / 6, "same") - np.convolve(clap, np.ones(40) / 40, "same")
    clap *= env(0.2, 0, 0.05)

    nbars = int(DUR / (4 * BEAT))
    for bar in range(nbars):
        root, chord = prog_[bar % 4]
        tb = bar * 4 * BEAT
        last = bar == nbars - 1
        # pad
        L = 4 * BEAT + 0.6
        tt = np.arange(int(L * SR)) / SR
        e = np.minimum(tt / 0.4, 1) * np.minimum(1, np.maximum(0, (L - tt) / 0.6))
        pad = sum(np.sin(2 * np.pi * midi(m) * tt) + 0.5 * np.sin(2 * np.pi * midi(m) * 1.004 * tt) for m in chord)
        add(pad * e, tb, 0.035)
        if last:
            add(kick, tb, 0.9)
            ring = sum(np.sin(2 * np.pi * midi(m + 12) * tt) for m in chord) * np.exp(-tt / 0.9)
            add(ring, tb, 0.05)
            continue
        for b in range(4):
            tq = tb + b * BEAT
            add(kick, tq, 0.85 if b % 2 == 0 else 0.55)
            if b % 2 == 1:
                add(clap, tq, 0.10)
            add(hat, tq + BEAT / 2, 0.05)
            add(hat, tq + BEAT / 4, 0.015)
            add(hat, tq + 3 * BEAT / 4, 0.015)
        # bass: 8ths on root
        for k in range(8):
            L = BEAT / 2
            tt = np.arange(int(L * SR)) / SR
            f0 = midi(root - 12)
            sig = sum(np.sin(2 * np.pi * f0 * h * tt) / h for h in (1, 2, 3))
            add(sig * np.exp(-tt / 0.12), tb + k * BEAT / 2, 0.16 if k % 2 == 0 else 0.10)
        # arp: 16ths, pattern varies per video
        pat = [[0, 1, 2, 1], [0, 2, 1, 2], [2, 1, 0, 1]][v["seed"]]
        for k in range(16):
            m = chord[pat[k % 4]] + 12 + (12 if k % 8 == 6 else 0)
            L = 0.35
            tt = np.arange(int(L * SR)) / SR
            sig = (np.sin(2 * np.pi * midi(m) * tt) + 0.3 * np.sin(4 * np.pi * midi(m) * tt)) * np.exp(-tt / 0.08)
            add(sig, tb + k * BEAT / 4, 0.035 if bar > 0 else 0.02)

    # SFX: on every cut, a soft swell into the cut and a bell on the chord root
    for a, _b, _fn in v["scenes"][1:]:
        bar = int(a / (4 * BEAT)) % 4
        root = prog_[bar][0]
        L = 0.45
        sw = rng.standard_normal(int(L * SR))
        sw = np.convolve(sw, np.ones(12) / 12, "same") * (np.arange(len(sw)) / len(sw)) ** 2
        add(sw, a - L, 0.05)
        tt = np.arange(int(1.2 * SR)) / SR
        bell = (np.sin(2 * np.pi * midi(root + 24) * tt) + 0.25 * np.sin(2 * np.pi * midi(root + 31) * tt))
        add(bell * np.exp(-tt / 0.35), a, 0.06)
    # typing ticks, on the 16th grid, tucked under the music
    for t0, t1 in typing_windows:
        k = math.ceil(t0 / (BEAT / 4))
        while k * BEAT / 4 < t1:
            tick = np.diff(rng.standard_normal(int(0.012 * SR) + 1)) * env(0.012, 0, 0.003)
            add(tick, k * BEAT / 4, 0.05)
            k += 1

    # feedback delay (dotted 8th) for space
    dl = int(0.75 * BEAT * SR)
    wet = np.zeros(n)
    for r in range(1, 4):
        wet[dl * r:] += out[: n - dl * r] * (0.22 ** r)
    out = out + wet
    fade = np.clip((DUR - t_all) / 0.4, 0, 1)
    out = np.tanh(out * 1.4) * fade
    out *= 0.89 / max(1e-9, np.abs(out).max())
    return out


def write_wav(path, x):
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


TYPING = {
    "archive": [(4.3, 5.0), (10.4, 11.1)],
    "rust-trend": [(4.3, 5.2)],
    "rust-timeline": [(4.3, 5.5)],
}


def main():
    name = sys.argv[1]
    v = VIDEOS[name]
    outdir = HERE.parent / name
    outdir.mkdir(exist_ok=True)
    if "--still" in sys.argv:
        sd = HERE / "stills"
        sd.mkdir(exist_ok=True)
        for t in sys.argv[sys.argv.index("--still") + 1:]:
            render(v, float(t)).save(sd / f"{name}-{float(t):05.2f}.png")
        return
    wav = HERE / f"{name}.wav"
    write_wav(wav, synth(v, TYPING[name]))
    poster = render(v, v["poster"])
    poster.save(outdir / "brag.jpg", quality=92)
    ff = subprocess.Popen([
        "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
        "-r", str(FPS), "-i", "-", "-i", str(wav), "-c:v", "libx264", "-preset", "medium", "-crf", "20",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart",
        str(outdir / "brag.mp4")], stdin=subprocess.PIPE)
    for i in range(int(DUR * FPS)):
        img = poster if i == 0 else render(v, i / FPS)  # poster baked in as frame 0
        ff.stdin.write(img.tobytes())
    ff.stdin.close()
    if ff.wait() != 0:
        sys.exit("ffmpeg failed")
    print(outdir / "brag.mp4")


if __name__ == "__main__":
    main()
