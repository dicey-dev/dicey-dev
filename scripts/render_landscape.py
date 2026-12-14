#!/usr/bin/env python3
"""Render the pixel-art sunset contribution ridge + live stats HUD for github.com/dicey-dev.

Fetches the past 52 weeks of public GitHub contributions via GraphQL (using
GITHUB_TOKEN in CI or `gh auth token` locally) and writes assets/landscape.png.
Deterministic for a given contribution calendar so CI only commits when counts change.
"""
import json
import math
import os
import subprocess
import urllib.request
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

USERNAME = os.environ.get("GITHUB_USERNAME", "dicey-dev")
ROOT = Path(__file__).resolve().parent.parent
OUT_PATH = Path(os.environ.get("LANDSCAPE_OUT", ROOT / "assets" / "landscape.png"))

W, H = 424, 110
SCALE = 4  # crisp pixel-art upscale (1696 x 440)


def get_token() -> str:
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if token:
        return token
    try:
        return subprocess.check_output(["gh", "auth", "token"], text=True).strip()
    except Exception as exc:
        raise RuntimeError("Set GITHUB_TOKEN or log in with `gh auth login`.") from exc


def fetch_contributions(username: str, token: str) -> dict:
    query = """
    query($login: String!) {
      user(login: $login) {
        contributionsCollection {
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays {
                date
                contributionCount
              }
            }
          }
        }
      }
    }
    """
    payload = json.dumps({"query": query, "variables": {"login": username}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "dicey-dev-landscape-renderer",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if "errors" in data:
        raise RuntimeError(f"GraphQL error: {data['errors']}")

    cal = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    raw_weeks = cal["weeks"]
    weeks = [sum(d["contributionCount"] for d in w["contributionDays"]) for w in raw_weeks]
    days = [d["contributionCount"] for w in raw_weeks for d in w["contributionDays"]]

    if len(weeks) < 53:
        weeks = [0] * (53 - len(weeks)) + weeks
    elif len(weeks) > 53:
        weeks = weeks[-53:]

    best_streak = cur = 0
    for c in days:
        if c > 0:
            cur += 1
            if cur > best_streak:
                best_streak = cur
        else:
            cur = 0

    return {
        "weeks": weeks,
        "total": int(cal["totalContributions"]),
        "peak_week": max(weeks) if weeks else 0,
        "peak_idx": max(range(len(weeks)), key=lambda i: weeks[i]) if weeks else 0,
        "active_weeks": sum(1 for v in weeks if v > 0),
        "total_weeks": len(weeks),
        "active_days": sum(1 for c in days if c > 0),
        "max_day": max(days) if days else 0,
        "best_streak": best_streak,
    }


def hex_rgba(h: str) -> tuple[int, int, int, int]:
    h = h.lstrip("#")
    if len(h) == 6:
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), 255)
    if len(h) == 8:
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), int(h[6:8], 16))
    raise ValueError(f"Unsupported color: {h}")


def lerp_color(c0: tuple[int, int, int], c1: tuple[int, int, int], f: float) -> tuple[int, int, int, int]:
    return (
        round(c0[0] + (c1[0] - c0[0]) * f),
        round(c0[1] + (c1[1] - c0[1]) * f),
        round(c0[2] + (c1[2] - c0[2]) * f),
        255,
    )


def load_mono_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [
            "/usr/share/fonts/TTF/JetBrainsMono-Bold.ttf",
            "/usr/share/fonts/TTF/DejaVuSansMono-Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf",
            "/usr/share/fonts/liberation/LiberationMono-Bold.ttf",
        ]
        if bold
        else [
            "/usr/share/fonts/TTF/JetBrainsMono-Regular.ttf",
            "/usr/share/fonts/TTF/DejaVuSansMono.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
            "/usr/share/fonts/liberation/LiberationMono-Regular.ttf",
        ]
    )
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def render_canvas(weeks: list[int], peak_idx: int, t: float = 0.0) -> Image.Image:
    peak = max(weeks) if weeks else 0
    if peak <= 0:
        ridge = [76] * len(weeks)
    else:
        ridge = [76 - round(39 * ((v / peak) ** 0.82)) for v in weeks]

    img = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    px = img.load()

    # Sky vertical gradient (0..88)
    stops = [hex_rgba(c)[:3] for c in ("#292450", "#724589", "#ef747d", "#ffb072", "#fbd294")]
    for y in range(H):
        pos = min(1.0, y / 88.0) * 4.0
        idx = min(3, int(pos))
        col = lerp_color(stops[idx], stops[idx + 1], pos - idx)
        for x in range(W):
            px[x, y] = col

    def rect(x: float, y: float, w: float, h: float, color: str) -> None:
        x0 = round(x)
        y0 = round(y)
        rw = round(w)
        rh = round(h)
        if rw <= 0 or rh <= 0:
            return
        x1 = min(W, x0 + rw)
        y1 = min(H, y0 + rh)
        x0 = max(0, x0)
        y0 = max(0, y0)
        if x0 >= x1 or y0 >= y1:
            return
        sr, sg, sb, sa = hex_rgba(color)
        if sa == 255:
            col = (sr, sg, sb, 255)
            for yy in range(y0, y1):
                for xx in range(x0, x1):
                    px[xx, yy] = col
        else:
            a = sa / 255.0
            ia = 1.0 - a
            for yy in range(y0, y1):
                for xx in range(x0, x1):
                    dr, dg, db, _ = px[xx, yy]
                    px[xx, yy] = (
                        round(sr * a + dr * ia),
                        round(sg * a + dg * ia),
                        round(sb * a + db * ia),
                        255,
                    )

    seed = 155

    def rnd() -> float:
        nonlocal seed
        seed = (seed * 16807) % 2147483647
        return seed / 2147483647

    # Stars
    for i in range(70):
        x = rnd() * W
        y = rnd() * 32
        rect(x, y, 1, 1, "#ffdec0" if i % 7 == 0 else "#eee8ff72")
        if i % 18 == 0:
            rect(x - 1, y, 3, 1, "#ffcda7")
            rect(x, y - 1, 1, 3, "#fff4cf")

    # Slotted sunset sun
    for y in range(-20, 21):
        w = round(math.sqrt(400 - y * y))
        if y not in (6, 10, 15, 16):
            rect(288 - w, 41 + y, 2 * w, 1, "#fff4bd" if y < 4 else "#ffdb95")

    # Clouds
    for _ in range(23):
        cx = ((rnd() * 496 + t * 0.9) % 496) - 56
        cy = 15 + rnd() * 29
        for _ in range(5):
            rect(cx + rnd() * 25, cy + rnd() * 3, int(rnd() * 32) + 3, 1, "#ffc6ae44")

    # Distant mountain silhouettes
    for k in range(2):
        walk = 0.0
        for x in range(0, W, 2):
            walk = walk * 0.88 + rnd() * 3 - 1.5
            y = 53 + 9 * k + walk + 6 * math.sin(x / 25 + k) + 4 * math.cos(x / 9 + k * 2)
            rect(x, y, 2, 85 - y, "#704674" if k else "#ad5779")

    # Foreground contribution ridge
    for x in range(W):
        i = x // 8
        j = (x % 8) - 4
        top = ridge[i]
        step = -1 if j < 0 else (1 if j > 0 else 0)
        neighbor = ridge[max(0, min(52, i + step))]
        y = round(top + ((neighbor - top) * abs(j)) / 8)
        rect(x, y, 1, 87 - y, "#332b54")
        rect(x, y, 1, 2, "#a46783" if (neighbor > top and j >= 0) else "#705077")
        if x % 2 == 0:
            rect(x, 78 - rnd() * 6, 2, 9, "#222243")

    # Subtle glowing summit beacon on the peak week
    if peak > 0:
        px_peak = peak_idx * 8 + 4
        py_peak = ridge[peak_idx]
        rect(px_peak - 1, py_peak - 2, 3, 1, "#ffb95799")
        rect(px_peak, py_peak - 3, 1, 3, "#fff4cf")

    # Water and sunset reflections
    for y in range(82, H):
        water_col = "#9e567b" if y < 85 else ("#664570" if y < 92 else ("#40355f" if y < 101 else "#282545"))
        rect(0, y, W, 1, water_col)
        for _ in range(11):
            rect(rnd() * W, y, 2 + int(rnd() * 20), 1, "#ed9c9e44")
        rect(
            288 + math.sin(t * 1.8 + y * 21) * 7 - rnd() * 15,
            y,
            int(8 + rnd() * 22),
            1,
            "#ffac77" if (y % 3) else "#ffe1aa",
        )

    # Shoreline + pines
    def pine(px_x: int, px_y: int, ph: int) -> None:
        rect(px_x, px_y - ph, 2, ph, "#181a35")
        for j in range(4):
            pw = ph * (0.07 + j * 0.04)
            for k in range(int(pw) + 1):
                rect(px_x - k, px_y - ph + j * ph * 0.17 + k * 1.55, k * 2 + 2, 2, "#181a35")

    for x in range(W):
        d = min(x, 423 - x)
        if d < 105:
            y = round(76 + d * 0.34 + math.sin(x / 9) * 2)
            rect(x, y, 1, 111 - y, "#171831")
            if x % 5 == 0 and d < 82:
                pine(x, y, round((87 - d) * (0.15 + rnd() * 0.45)))

    # Passing boat
    bx = ((t * 3) % 225) + 95
    rect(bx, 96, 15, 2, "#171831")
    rect(bx + 2, 98, 11, 1, "#171831")
    rect(bx + 4, 93, 6, 3, "#211c34")
    rect(bx + 5, 94, 3, 1, "#ffc890")
    rect(bx + 9, 88, 1, 6, "#181931")
    rect(bx + 9, 88, 3, 1, "#ffb78b")

    return img


def compose_card(canvas: Image.Image, stats: dict) -> Image.Image:
    cw, ch = W * SCALE, H * SCALE
    upscaled = canvas.resize((cw, ch), Image.Resampling.NEAREST)
    footer_h = 104
    card_w = cw
    card_h = ch + footer_h
    radius = 20

    card = Image.new("RGBA", (card_w, card_h), (18, 20, 25, 255))
    card.paste(upscaled, (0, 0))

    draw = ImageDraw.Draw(card)
    # Subtle separator between lake and HUD strip
    draw.line((0, ch, card_w, ch), fill=(39, 46, 58, 255), width=2)

    font_label = load_mono_font(18, bold=False)
    font_val = load_mono_font(30, bold=True)
    font_sub = load_mono_font(18, bold=False)

    avg_wk = stats["total"] / max(1, stats["total_weeks"])
    items = [
        ("CONTRIBUTIONS · 1Y", f"{stats['total']:,}", f"{avg_wk:.1f}/wk avg", (236, 230, 218, 255)),
        ("ACTIVE WEEKS", f"{stats['active_weeks']}/{stats['total_weeks']}", "weekly ridge", (123, 224, 195, 255)),
        ("PEAK WEEK", f"{stats['peak_week']}", f"max {stats['max_day']}/day", (255, 185, 87, 255)),
        ("ACTIVE DAYS", f"{stats['active_days']}", f"best streak {stats['best_streak']}d", (255, 186, 148, 255)),
    ]

    col_w = card_w // len(items)
    for idx, (label, val, sub, val_col) in enumerate(items):
        x0 = idx * col_w
        if idx > 0:
            draw.line((x0, ch + 18, x0, card_h - 18), fill=(39, 46, 58, 255), width=2)
        px = x0 + 30
        draw.text((px, ch + 18), label, fill=(139, 148, 158, 255), font=font_label)
        draw.text((px, ch + 46), val, fill=val_col, font=font_val)
        vb = draw.textbbox((px, ch + 46), val, font=font_val)
        draw.text((vb[2] + 14, ch + 56), sub, fill=(160, 167, 183, 255), font=font_sub)

    mask = Image.new("L", (card_w, card_h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, card_w - 1, card_h - 1), radius=radius, fill=255)
    out = Image.new("RGBA", (card_w, card_h), (0, 0, 0, 0))
    out.paste(card, (0, 0), mask)
    ImageDraw.Draw(out).rounded_rectangle(
        (1, 1, card_w - 2, card_h - 2), radius=radius, outline=(39, 46, 58, 255), width=2
    )
    return out


def main() -> None:
    token = get_token()
    stats = fetch_contributions(USERNAME, token)
    canvas = render_canvas(stats["weeks"], stats["peak_idx"], t=0.0)
    card = compose_card(canvas, stats)
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    card.save(OUT_PATH, optimize=True)
    print(
        f"Rendered {OUT_PATH} ({OUT_PATH.stat().st_size // 1024} KB) — "
        f"{stats['total']} contributions, {stats['active_weeks']}/{stats['total_weeks']} active weeks, "
        f"peak {stats['peak_week']}/wk, {stats['active_days']} active days (streak {stats['best_streak']}d)"
    )


if __name__ == "__main__":
    main()
