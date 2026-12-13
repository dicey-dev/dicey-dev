#!/usr/bin/env python3
"""
Build the authentic 8-logo ASCII-scatter fastfetch SVGs.

Pipeline
  1. Each logo is an official vector mark (Devicon / Simple Icons via jsdelivr; Omarchy
     from the locally installed ~/.local/share/omarchy/icon.png pixel mark), recoloured
     to flat brand colours.
  2. The vector is rendered with rsvg-convert so every character cell (6.6 x 12 px, the
     shape of a monospace glyph) is supersampled at 11 x 20 px.
  3. Each cell is shape-matched against a set of ASCII templates
     (#  / \\  [ ]  _ - |  o " ' .  space) -> the glyph whose "occupied region" best fits
     the real logo inside that cell. Placement (scale + sub-cell offset) is searched to
     minimise total residual, so edges, letters and spokes land on cell boundaries.
  4. Every glyph is a particle. Particles are matched between consecutive logos with an
     optimal assignment (scipy linear_sum_assignment, cyclic sweeps).
  5. Each particle gets its own @keyframes: hold -> outward radial scatter -> reassemble
     into the next logo, colour easing between brand palettes; the glyph itself swaps
     mid-flight (shared visibility keyframes), so letters scramble while airborne.

Outputs (workspace dir): fastfetch-dark.svg, fastfetch-light.svg, fastfetch-logos.json,
fastfetch-logos.txt
"""
import json
import math
import os
import random
import re
import subprocess
import sys
import tempfile
from io import BytesIO

import numpy as np
from PIL import Image
from scipy.optimize import linear_sum_assignment

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "logo-src")

COLS = int(os.environ.get("FF_COLS", 38))   # character grid
ROWS = int(os.environ.get("FF_ROWS", 20))
CW, CH = 6.6, 12.0     # display cell (monospace glyph box)
SX, SY = 11, 20        # supersamples per cell (same 0.55 aspect)
P = 3.8                # seconds per logo (hold + transition)
H = 2.3                # crisp hold
PIX = 0.12             # still assembled before shedding
NLOG = 8
C = P * NLOG
SWAP = 3.06            # glyph swap moment inside each period (every particle is airborne)

# Shuffled cycle (Arch must open the loop at t=0)
ORDER = ["arch", "rust", "omarchy", "docker", "python", "k8s", "typescript", "spark"]

WHITE = "#ffffff"
FILL = "#"


def read(name):
    with open(os.path.join(SRC, name)) as f:
        return f.read()


def path_d(txt, idx=0):
    return re.findall(r'\sd="([^"]+)"', txt)[idx]


def omarchy_rects():
    """The real Omarchy mark is pixel art (15x15 units of 20px in icon.png)."""
    im = Image.open(os.path.expanduser("~/.local/share/omarchy/icon.png")).convert("RGBA")
    u = im.size[0] // 15
    return [(gx, gy) for gy in range(15) for gx in range(15)
            if im.getpixel((gx * u + u // 2, gy * u + u // 2))[3] > 128]


def build_logos():
    arch = read("archlinux-original.svg")
    py = read("python-original.svg")
    k8s_si = read("kubernetes.svg")
    spark = read("apachespark-original.svg")
    ts = read("typescript.svg")
    rust = read("rust.svg")
    docker = read("docker.svg")

    arch_d = re.search(r'd="(m 61\.11[^"]+)"', arch).group(1)
    py_ds = re.findall(r'<path fill="url\(#python-original-[ab]\)" d="([^"]+)"', py)
    om_d = "".join(f"M{x} {y}h1v1h-1z" for x, y in omarchy_rects())

    logos = {
        "arch": dict(label="Arch", vb=(0, 0, 128, 128),
                     svg=f'<path fill="{{c0}}" fill-rule="evenodd" transform="translate(0 -20.973)" d="{arch_d}"/>',
                     dark=["#1793d1"], light=["#1793d1"]),
        # pixel art: 1 Omarchy unit = 2 cols x 1 row (13.2 x 12 px, ~square)
        "omarchy": dict(label="Omarchy", vb=(0, 0, 15, 15), pixel=(2, 1),
                        svg=f'<path fill="{{c0}}" d="{om_d}"/>',
                        dark=["#9ece6a"], light=["#4f8a1e"]),
        "python": dict(label="Python", vb=(0, 0, 128, 128),
                       svg=(f'<g transform="translate(0 10.26)"><path fill="{{c0}}" d="{py_ds[0]}"/>'
                            f'<path fill="{{c1}}" d="{py_ds[1]}"/></g>'),
                       dark=["#3776ab", "#ffd43b"], light=["#3776ab", "#d9a400"]),
        "typescript": dict(label="TypeScript", vb=(0, 0, 24, 24),
                           # Simple Icons mark: the white "TS" is knocked out -> crisp negative space
                           size=0.86,   # solid square reads larger than the other marks
                           svg=f'<path fill="{{c0}}" d="{path_d(ts)}"/>',
                           dark=["#3178c6"], light=["#3178c6"]),
        "rust": dict(label="Rust", vb=(0, 0, 24, 24),
                     svg=f'<path fill="{{c0}}" d="{path_d(rust)}"/>',
                     dark=["#f46623"], light=["#ce422b"]),
        "docker": dict(label="Docker", vb=(0, 0, 24, 24),
                       svg=f'<path fill="{{c0}}" d="{path_d(docker)}"/>',
                       dark=["#2496ed"], light=["#1d7fd6"]),
        # Simple Icons mark: helm wheel knocked out of the heptagon
        "k8s": dict(label="K8s", vb=(0, 0, 24, 24),
                    svg=f'<path fill="{{c0}}" d="{path_d(k8s_si)}"/>',
                    dark=["#326ce5"], light=["#326ce5"]),
        "spark": dict(label="Spark", vb=(0, 0, 128, 128),
                      svg=f'<path fill="{{c0}}" d="{path_d(spark)}"/>',
                      dark=["#e25a1c"], light=["#e25a1c"]),
    }
    out = []
    for k in ORDER:
        d = logos[k]
        d["id"] = k
        out.append(d)
    return out


def fill_colors(markup, cols):
    for i, c in enumerate(cols):
        markup = markup.replace("{c%d}" % i, c)
    return markup


def rsvg(svg_text, w, h):
    with tempfile.NamedTemporaryFile("w", suffix=".svg", delete=False) as f:
        f.write(svg_text)
        name = f.name
    try:
        png = subprocess.check_output(["rsvg-convert", "-w", str(w), "-h", str(h), name])
    finally:
        os.unlink(name)
    return np.array(Image.open(BytesIO(png)).convert("RGBA"))


# ------------------------------------------------------------- ASCII templates
def _templates():
    """(glyph, mask[SY*SX]) -- the region of a cell each glyph stands for."""
    v, u = np.mgrid[0:SY, 0:SX]
    u = (u + 0.5) / SX
    v = (v + 0.5) / SY
    T = [(" ", np.zeros_like(u)), (FILL, np.ones_like(u))]

    def glyph_for(theta, off):
        a = math.degrees(theta) % 360
        sector = int(((a + 22.5) % 360) // 45)  # 0=right 1=down-right 2=down ... (v points down)
        if off < 0:          # region covers 3/4 of the cell
            return FILL
        small = off > 0.1
        return {
            0: "|" if small else "]",
            1: "." if small else "/",
            2: "_" if small else "o",
            3: "," if small else "\\",
            4: "|" if small else "[",
            5: "'" if small else "/",
            6: "'" if small else '"',
            7: "'" if small else "\\",
        }[sector]

    for i in range(16):
        th = 2 * math.pi * i / 16
        nx, ny = math.cos(th), math.sin(th)
        d = (u - 0.5) * nx + (v - 0.5) * ny
        for off in (-0.22, 0.0, 0.22):
            T.append((glyph_for(th, off), (d > off).astype(float)))
    # thin strokes through the cell
    for i in range(8):
        th = math.pi * i / 8
        nx, ny = math.cos(th), math.sin(th)
        d = np.abs((u - 0.5) * nx + (v - 0.5) * ny)
        a = math.degrees(th)
        g = "|" if a < 22.5 or a >= 157.5 else ("\\" if a < 67.5 else ("-" if a < 112.5 else "/"))
        T.append((g, (d < 0.17).astype(float)))
    # small centred blob
    T.append(("o", (((u - 0.5) / 0.32) ** 2 + ((v - 0.58) / 0.22) ** 2 < 1).astype(float)))
    glyphs = [t[0] for t in T]
    masks = np.stack([t[1].ravel() for t in T])
    # tiny bias: prefer the plain fill / space when it is a toss-up
    bias = np.array([0.0 if g in (" ", FILL) else 2.5 for g in glyphs])
    return glyphs, masks, bias


GLYPHS, MASKS, BIAS = _templates()


def bbox(logo):
    x0, y0, vw, vh = logo["vb"]
    R = 1024
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x0} {y0} {vw} {vh}" '
           f'width="{R}" height="{R}">{fill_colors(logo["svg"], ["#000"] * 4)}</svg>')
    a = rsvg(svg, R, R)[:, :, 3]
    ys, xs = np.nonzero(a > 8)
    return (x0 + xs.min() / R * vw, y0 + ys.min() / R * vh,
            (xs.max() + 1 - xs.min()) / R * vw, (ys.max() + 1 - ys.min()) / R * vh)


def asciify(logo, tf):
    """Render in raster space (1 cell = SX x SY px) and pick a glyph + colour per cell."""
    pal = logo["dark"]
    Wr, Hr = COLS * SX, ROWS * SY
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {Wr} {Hr}" width="{Wr}" height="{Hr}">'
           f'<g transform="{tf}">{fill_colors(logo["svg"], pal)}</g></svg>')
    img = rsvg(svg, Wr, Hr).astype(np.float32)
    alpha = img[:, :, 3] / 255.0
    pc = np.array([[int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in pal], np.float32)
    idx = ((img[:, :, None, :3] - pc[None, None]) ** 2).sum(-1).argmin(-1)

    def cells(a):
        return a.reshape(ROWS, SY, COLS, SX).transpose(0, 2, 1, 3).reshape(ROWS * COLS, SY * SX)

    occ_k = np.stack([cells(alpha * (idx == k)) for k in range(len(pal))])  # K, cells, px
    cover = occ_k.sum(-1)
    prim = cover.argmax(0)
    occ = occ_k[prim, np.arange(ROWS * COLS)]
    cost = (occ ** 2).sum(-1)[:, None] - 2 * occ @ MASKS.T + MASKS.sum(-1)[None, :] + BIAS[None, :]
    best = cost.argmin(-1)
    resid = float(cost[np.arange(len(best)), best].sum())
    out = []
    for ci in range(ROWS * COLS):
        g = GLYPHS[best[ci]]
        if g != " ":
            out.append((ci % COLS, ci // COLS, g, int(prim[ci])))
    return out, resid


def fit_logo(logo):
    bx0, by0, bw, bh = bbox(logo)
    Wr, Hr = COLS * SX, ROWS * SY
    if logo.get("pixel"):
        px, py = logo["pixel"]
        sx_, sy_ = px * SX, py * SY
        ox = round((COLS - bw * px) / 2) * SX - bx0 * sx_
        oy = round((ROWS - bh * py) / 2) * SY - by0 * sy_
        tf = f"translate({ox} {oy}) scale({sx_} {sy_})"
        cells, r = asciify(logo, tf)
        return tf, cells, r
    best = None
    fitw, fith = (COLS - 1.0) * SX, (ROWS - 0.6) * SY
    for k in (1.0, 0.97, 0.94):
        s = min(fitw / bw, fith / bh) * k * logo.get("size", 1.0)
        cx = (Wr - bw * s) / 2 - bx0 * s
        cy = (Hr - bh * s) / 2 - by0 * s
        for dx in (-0.375, -0.125, 0.125, 0.375):
            for dy in (-0.375, -0.125, 0.125, 0.375):
                tf = f"translate({cx + dx * SX:.3f} {cy + dy * SY:.3f}) scale({s:.6f})"
                cells, r = asciify(logo, tf)
                if best is None or r < best[2]:
                    best = (tf, cells, r)
    return best


def chain_assign(slots_xy):
    """slots_xy[k]: (N,2) positions in cells. Returns per-logo particle order."""
    n = len(slots_xy[0])
    order = [np.arange(n) for _ in range(NLOG)]
    asp = np.array([CW / CH, 1.0])

    def cost(a, b):
        return (((a[:, None, :] - b[None, :, :]) * asp) ** 2).sum(-1)

    for k in range(1, NLOG):
        _, col = linear_sum_assignment(cost(slots_xy[k - 1][order[k - 1]], slots_xy[k]))
        order[k] = col
    for _ in range(4):
        for k in range(NLOG):
            prv = slots_xy[(k - 1) % NLOG][order[(k - 1) % NLOG]]
            nxt = slots_xy[(k + 1) % NLOG][order[(k + 1) % NLOG]]
            _, col = linear_sum_assignment(cost(prv, slots_xy[k]) + cost(nxt, slots_xy[k]))
            order[k] = col
    return order


def fmt(v, nd=2):
    s = f"{v:.{nd}f}".rstrip("0").rstrip(".")
    if s.startswith("0."):
        s = s[1:]
    elif s.startswith("-0."):
        s = "-" + s[2:]
    return s if s not in ("", "-") else "0"


def build():
    rng = random.Random(11)
    logos = build_logos()
    arts = []
    for lg in logos:
        tf, cells, r = fit_logo(lg)
        lg["tf"] = tf
        arts.append(cells)
        print(f"  {lg['id']:<11} glyphs={len(cells):4d}  residual={r:9.0f}")
    N = max(len(a) for a in arts)
    # pad: extra particles are invisible ghosts parked on random glyphs of that logo
    padded = []
    for a in arts:
        extra = [(*a[rng.randrange(len(a))][:2], None, 0) for _ in range(N - len(a))]
        padded.append(list(a) + extra)
    xy = [np.array([[c[0] + 0.5, c[1] + 0.5] for c in a], float) for a in padded]
    order = chain_assign(xy)
    slots = [[padded[k][j] for j in order[k]] for k in range(NLOG)]

    cx, cy = COLS / 2, ROWS / 2
    parts = []
    for i in range(N):
        tr = []
        for k in range(NLOG):
            x, y = slots[k][i][0] + 0.5, slots[k][i][1] + 0.5
            nx, ny = slots[(k + 1) % NLOG][i][0] + 0.5, slots[(k + 1) % NLOG][i][1] + 0.5
            vx, vy = (x - cx) * CW, (y - cy) * CH       # isotropic px space
            r0 = math.hypot(vx, vy)
            if r0 < 6:
                a = rng.uniform(0, 2 * math.pi)
                vx, vy, r0 = math.cos(a), math.sin(a), 1.0
            ang = math.atan2(vy, vx) + rng.uniform(-0.5, 0.5)
            rr = min(r0 * 1.12 + rng.uniform(22, 78), 150)
            sx = cx + math.cos(ang) * rr / CW
            sy = cy + math.sin(ang) * rr / CH
            sx = sx * 0.82 + (x + nx) / 2 * 0.18
            sy = sy * 0.82 + (y + ny) / 2 * 0.18
            sx = max(-COLS * 0.2, min(COLS * 1.2, sx))
            sy = max(-ROWS * 0.12, min(ROWS * 1.12, sy))
            frac = min(r0 / 130, 1)
            t0 = k * P + H + PIX + 0.26 * (1 - frac) * rng.uniform(0.5, 1.0)   # rim sheds first
            t2 = (k + 1) * P - 0.08 - rng.uniform(0, 0.16)
            t1 = t0 + (t2 - t0) * rng.uniform(0.42, 0.5)
            tr.append(dict(t0=t0, t1=t1, t2=t2, sx=sx - 0.5, sy=sy - 0.5))
        parts.append(tr)
    return dict(logos=logos, slots=slots, parts=parts, N=N, arts=arts)


# ---------------------------------------------------------------- SVG output
THEMES = {
    "dark": dict(card="#0b0e14", bar="#11151f", border="#30363d", bar_border="#1e2430",
                 fg="#e6edf3", muted="#7d8590", key="#79c0ff", prompt="#7ee787", sep="#3b4252"),
    "light": dict(card="#ffffff", bar="#f6f8fa", border="#d0d7de", bar_border="#d8dee4",
                  fg="#1f2328", muted="#656d76", key="#0550ae", prompt="#1a7f37", sep="#c4ccd6"),
}
PALETTE = ["#f7768e", "#ff9e64", "#e0af68", "#9ece6a", "#7dcfff", "#bb9af7"]
W, HGT = 780, 324
LOGO_CX, LOGO_CY = 170, 192
MONO = "ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,'DejaVu Sans Mono','Liberation Mono',monospace"


def pct(t):
    return fmt(t / C * 100, 1) + "%"


def particle_css(data, theme):
    out = []
    for i in range(data["N"]):
        fr = []
        for k in range(NLOG):
            x, y, g, ci = data["slots"][k][i]
            prev = data["parts"][i][(k - 1) % NLOG]
            tr = data["parts"][i][k]
            start = 0.0 if k == 0 else prev["t2"]
            col = data["logos"][k][theme][ci]
            p = [pct(start), pct(tr["t0"])] + (["100%"] if k == 0 else [])
            fr.append(f"{','.join(p)}{{translate:{x}px {y}px;fill:{col}}}")
            fr.append(f"{pct(tr['t1'])}{{translate:{fmt(tr['sx'], 1)}px {fmt(tr['sy'], 1)}px}}")
        out.append(f"@keyframes p{i}{{{''.join(fr)}}}")
    return "\n".join(out)


def span_css():
    """Glyph visibility spans: class sAB = visible from logo A for B logos (swap mid-flight)."""
    out = []
    for a in range(NLOG):
        for b in range(1, NLOG + 1):
            if b == NLOG:      # same glyph in every logo: always visible, no class needed
                continue
            on = (a - 1) * P + SWAP
            off = (a + b - 1) * P + SWAP
            if off <= C:
                kf = f"0%{{visibility:hidden}}{pct(on)}{{visibility:visible}}{pct(off)},100%{{visibility:hidden}}"
            else:   # wraps past the loop end
                off -= C
                kf = f"0%{{visibility:visible}}{pct(off)}{{visibility:hidden}}{pct(on)},100%{{visibility:visible}}"
            if a == 0:
                # logo 0's run starts at t=0 and re-appears at the swap during 7 -> 0
                on_end = (NLOG - 1) * P + SWAP
                kf = (f"0%{{visibility:visible}}{pct(off)}{{visibility:hidden}}"
                      f"{pct(on_end)},100%{{visibility:visible}}")
            out.append(f"@keyframes s{a}{b}{{{kf}}}.s{a}{b}{{animation:s{a}{b} {fmt(C)}s step-end infinite}}")
    return "\n".join(out)


def glyph_runs(data, i):
    """Collapse the particle's 8 glyphs into cyclic runs of identical glyphs."""
    gs = [data["slots"][k][i][2] for k in range(NLOG)]
    if len(set(gs)) == 1:
        return [(0, NLOG, gs[0])] if gs[0] else []
    start = next(k for k in range(NLOG) if gs[k] != gs[k - 1])
    runs, k = [], 0
    while k < NLOG:
        a = (start + k) % NLOG
        b = 1
        while k + b < NLOG and gs[(start + k + b) % NLOG] == gs[a]:
            b += 1
        if gs[a]:
            runs.append((a, b, gs[a]))
        k += b
    return runs


def esc(g):
    return {"<": "&lt;", ">": "&gt;", "&": "&amp;"}.get(g, g)


def svg_doc(data, theme):
    t = THEMES[theme]
    N = data["N"]
    parts = []
    for i in range(N):
        txt = "".join((f'<text>{esc(g)}</text>' if b == NLOG else f'<text class="s{a}{b}">{esc(g)}</text>')
                      for a, b, g in glyph_runs(data, i))
        parts.append(f'<g style="animation-name:p{i}">{txt}</g>')
    css = f"""
text{{font-family:{MONO}}}
.ps>g{{animation:{fmt(C)}s cubic-bezier(.3,.62,.25,1) infinite both}}
.ps text{{font-size:11.5px;font-weight:700;text-anchor:middle;dominant-baseline:central;transform:scale({fmt(1 / CW, 4)},{fmt(1 / CH, 4)})}}
.t{{fill:{t['fg']};font-size:14px}}
.k{{fill:{t['key']};font-weight:700}}
.m{{fill:{t['muted']};font-size:12px}}
@media (prefers-reduced-motion:reduce){{.ps g,.ps text{{animation-play-state:paused}}}}
{span_css()}
{particle_css(data, theme)}
"""
    gx = LOGO_CX - COLS / 2 * CW
    gy = LOGO_CY - ROWS / 2 * CH
    ix = 352
    kv = [("System", "Arch btw"), ("Focus", "Tangled backends + slop ui"),
          ("Upstream", "@omacom · @corridor"), ("Stack", "polyglot wannabe")]
    y0 = 132
    info = [f'<text class="t" x="{ix}" y="{y0}" style="font-weight:700"><tspan fill="{t["key"]}">divy</tspan>'
            f'@<tspan fill="{t["key"]}">dicey-dev</tspan></text>',
            f'<text x="{ix}" y="{y0 + 20}" fill="{t["sep"]}" style="font-size:14px">{"─" * 26}</text>']
    for j, (k, v) in enumerate(kv):
        info.append(f'<text class="t" x="{ix}" y="{y0 + 46 + j * 24}"><tspan class="k">{k}</tspan>'
                    f'<tspan x="{ix + 92}">{v}</tspan></text>')
    sw_y = y0 + 46 + 4 * 24 - 4
    info += [f'<rect x="{ix + j * 30}" y="{sw_y}" width="24" height="12" rx="2" fill="{c}"/>'
             for j, c in enumerate(PALETTE)]
    body = f"""<defs><clipPath id="cl"><rect x="1" y="34" width="{W - 2}" height="{HGT - 35}" rx="10"/></clipPath></defs>
<rect x=".5" y=".5" width="{W - 1}" height="{HGT - 1}" rx="12" fill="{t['card']}" stroke="{t['border']}"/>
<path d="M.5 33V12.5a12 12 0 0 1 12-12h{W - 25}a12 12 0 0 1 12 12V33z" fill="{t['bar']}"/>
<path d="M.5 33.5h{W - 1}" stroke="{t['bar_border']}"/>
<circle cx="20" cy="17" r="5.5" fill="#f7768e"/><circle cx="38" cy="17" r="5.5" fill="#e0af68"/><circle cx="56" cy="17" r="5.5" fill="#9ece6a"/>
<text class="m" x="{W / 2}" y="21" text-anchor="middle">divy@arch: ~</text>
<text class="t" x="20" y="58"><tspan fill="{t['prompt']}">❯</tspan> fastfetch</text>
<g clip-path="url(#cl)"><g transform="translate({fmt(gx)} {fmt(gy)}) scale({CW} {CH}) translate(.5 .5)"><g class="ps">{''.join(parts)}</g></g></g>
{''.join(info)}"""
    head = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {HGT}" width="{W}" height="{HGT}" role="img" '
            f'aria-label="fastfetch: {", ".join(l["label"] for l in data["logos"])} ASCII logos">')
    return f"{head}<style>{css}</style>{body}</svg>"


def main():
    data = build()
    print("particles N =", data["N"])
    out_dir = os.path.abspath(os.path.join(HERE, "..", "assets"))
    os.makedirs(out_dir, exist_ok=True)
    for theme in ("dark", "light"):
        doc = svg_doc(data, theme)
        path = os.path.join(out_dir, f"fastfetch-{theme}.svg")
        with open(path, "w") as f:
            f.write(doc)
        print(f"wrote {path} ({len(doc) / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
