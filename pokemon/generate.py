#!/usr/bin/env python3
"""Draws an animated Pokémon party walking on top of your GitHub contribution graph.

Writes pokemon/party.svg. Standard library only.
Env: GITHUB_TOKEN (required), GH_LOGIN (defaults to the repo owner).
Sprites: PMDCollab SpriteCollab (CC BY-NC 4.0), https://github.com/PMDCollab/SpriteCollab
"""
import base64, json, math, os, random, re, struct, sys, urllib.request
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone

# ── your party: (name, national dex number, flies?) ─────────────────────────
PARTY = [
    ("CHARIZARD", 6, True),
    ("GRENINJA", 658, False),
    ("LATIOS", 381, True),
    ("PIKACHU", 25, False),
]

LOGIN = os.environ.get("GH_LOGIN") or os.environ.get("GITHUB_REPOSITORY_OWNER") or "zdad24"
TOKEN = os.environ.get("GITHUB_TOKEN")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "party.svg")

SPRITE_BASE = "https://raw.githubusercontent.com/PMDCollab/SpriteCollab/master/sprite"
ROW_RIGHT, ROW_LEFT = 2, 6          # PMD sheets: 8 direction rows, 2 = right, 6 = left
SCALE = 3                           # sprite pixel scale

W, H = 880, 330
CELL, GAP = 11, 3
GRID_TOP = 222
GROUND_Y = GRID_TOP - 4             # where feet land
LEVEL_COLORS = {
    "NONE": "#161b22", "FIRST_QUARTILE": "#0e4429", "SECOND_QUARTILE": "#006d32",
    "THIRD_QUARTILE": "#26a641", "FOURTH_QUARTILE": "#39d353",
}
NEON = "#39FF14"


def http(url, data=None, headers=None):
    req = urllib.request.Request(url, data=data, headers=headers or {})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def graphql(query, variables):
    body = json.dumps({"query": query, "variables": variables}).encode()
    res = json.loads(http("https://api.github.com/graphql", body, {
        "Authorization": f"bearer {TOKEN}", "Content-Type": "application/json",
        "User-Agent": "pokemon-party-readme"}))
    if "errors" in res:
        sys.exit(f"GraphQL error: {res['errors']}")
    return res["data"]


def contributions():
    d = graphql("""query($login:String!){ user(login:$login){
        contributionsCollection{ contributionYears contributionCalendar{
          weeks{ contributionDays{ date contributionCount contributionLevel } } } } } }""",
                {"login": LOGIN})["user"]["contributionsCollection"]
    weeks = d["contributionCalendar"]["weeks"]
    years = d["contributionYears"]
    aliases = " ".join(
        f'y{y}: contributionsCollection(from:"{y}-01-01T00:00:00Z", to:"{y}-12-31T23:59:59Z")'
        "{ contributionCalendar{ totalContributions } }" for y in years)
    yd = graphql(f"query($login:String!){{ user(login:$login){{ {aliases} }} }}", {"login": LOGIN})["user"]
    total = sum(v["contributionCalendar"]["totalContributions"] for v in yd.values())

    days = [day for w in weeks for day in w["contributionDays"]]
    streak, i = 0, len(days) - 1
    if days and days[i]["contributionCount"] == 0:   # today not counted yet
        i -= 1
    while i >= 0 and days[i]["contributionCount"] > 0:
        streak += 1
        i -= 1
    return weeks, total, streak


def png_size(data):
    return struct.unpack(">II", data[16:24])


def sprite(dex):
    base = f"{SPRITE_BASE}/{dex:04d}"
    anim = ET.fromstring(http(f"{base}/AnimData.xml"))
    walk = next(a for a in anim.iter("Anim") if a.findtext("Name") == "Walk")
    fw, fh = int(walk.findtext("FrameWidth")), int(walk.findtext("FrameHeight"))
    durations = [int(d.text) for d in walk.iter("Duration")]
    png = http(f"{base}/Walk-Anim.png")
    iw, ih = png_size(png)
    return {"fw": fw, "fh": fh, "iw": iw, "ih": ih, "frames": iw // fw,
            "cycle": sum(durations) / 60, "uri": "data:image/png;base64," + base64.b64encode(png).decode()}


def font_css(text):
    """Press Start 2P (OFL), subset to just the characters used."""
    try:
        css = http("https://fonts.googleapis.com/css2?family=Press+Start+2P&text="
                   + urllib.parse.quote("".join(sorted(set(text)))),
                   headers={"User-Agent": "Mozilla/5.0"}).decode()
        url = re.search(r"url\((https://[^)]+)\)", css).group(1)
        font = base64.b64encode(http(url)).decode()
        fmt = "woff2" if "woff2" in css else "truetype"
        return f"@font-face{{font-family:'P2P';src:url(data:font/{fmt};base64,{font}) format('{fmt}');}}"
    except Exception as e:   # falls back to monospace
        print("font fetch failed:", e)
        return ""


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;")


def build():
    weeks, total, streak = contributions()
    level = min(100, max(1, int(round(total ** (1 / 3), 6))))   # Pokémon Medium Fast curve: EXP = Lv³
    lo, hi = level ** 3, (level + 1) ** 3
    xp = 1.0 if level == 100 else (total - lo) / (hi - lo)

    rnd = random.Random(LOGIN)
    css, body = [], []

    # ── sky ────────────────────────────────────────────────────────────────
    body.append(f'<rect width="{W}" height="{H}" rx="10" fill="#0d1117"/>')
    for i in range(46):
        x, y = rnd.randint(8, W - 8), rnd.randint(70, GROUND_Y - 70)
        s = rnd.choice([2, 2, 2, 3])
        body.append(f'<rect class="tw" x="{x}" y="{y}" width="{s}" height="{s}" fill="#c9d1d9" '
                    f'style="animation-delay:-{rnd.uniform(0, 4):.2f}s;animation-duration:{rnd.uniform(2.5, 5):.2f}s"/>')
    css.append(".tw{animation:tw 4s steps(2) infinite}@keyframes tw{50%{opacity:.15}}")
    # pixel moon
    mx, my = W - 92, 82
    for dy in range(-4, 5):
        half = int(math.sqrt(max(0, 20.25 - dy * dy)))
        body.append(f'<rect x="{mx - half * 4}" y="{my + dy * 4}" width="{half * 8}" height="4" fill="#f0e6a8"/>')
    body.append(f'<rect x="{mx + 4}" y="{my - 8}" width="4" height="4" fill="#d4c97e"/>'
                f'<rect x="{mx - 8}" y="{my + 4}" width="8" height="4" fill="#d4c97e"/>')

    # ── HUD (battle-box style) ─────────────────────────────────────────────
    names = " · ".join(n for n, _, _ in PARTY)
    hud_texts = [f"{LOGIN.upper()}'S PARTY", f"LV{level}", "EXP", names,
                 f"{total:,} CONTRIBUTIONS", f"{streak} DAY STREAK"]
    body.append(f'<rect x="20" y="18" width="{W - 40}" height="44" rx="6" fill="#161b22" stroke="{NEON}" stroke-width="2"/>')
    body.append(f'<text x="36" y="36" class="t" fill="{NEON}">{esc(hud_texts[0])}</text>')
    body.append(f'<text x="36" y="52" class="t s" fill="#8b949e">{esc(names)}</text>')
    bx = max(360, 36 + len(names) * 8 + 40)   # keep clear of the party names
    body.append(f'<text x="{bx}" y="36" class="t" fill="#f0f6fc">:L{level}</text>')
    body.append(f'<text x="{bx}" y="52" class="t s" fill="#e3b341">EXP</text>')
    body.append(f'<rect x="{bx + 34}" y="45" width="150" height="7" rx="2" fill="#30363d"/>')
    body.append(f'<rect x="{bx + 34}" y="45" width="{max(2, 150 * xp):.1f}" height="7" rx="2" fill="#58a6ff"/>')
    body.append(f'<text x="{W - 36}" y="36" class="t" fill="#f0f6fc" text-anchor="end">{total:,} CONTRIBUTIONS</text>')
    body.append(f'<text x="{W - 36}" y="52" class="t s" fill="#ff7b72" text-anchor="end">{streak} DAY STREAK</text>')

    # ── contribution graph as the ground ───────────────────────────────────
    gx0 = (W - len(weeks) * (CELL + GAP) + GAP) // 2
    for wi, w in enumerate(weeks):
        for day in w["contributionDays"]:
            wd = date.fromisoformat(day["date"]).isoweekday() % 7
            body.append(f'<rect x="{gx0 + wi * (CELL + GAP)}" y="{GRID_TOP + wd * (CELL + GAP)}" width="{CELL}" '
                        f'height="{CELL}" rx="2" fill="{LEVEL_COLORS[day["contributionLevel"]]}"/>')
    gx1 = gx0 + len(weeks) * (CELL + GAP) - GAP

    # ── the party ──────────────────────────────────────────────────────────
    lane = (gx1 - gx0) / len(PARTY)
    for idx, (name, dex, flies) in enumerate(PARTY):
        sp = sprite(dex)
        fw, fh = sp["fw"] * SCALE, sp["fh"] * SCALE
        x0 = max(gx0 - fw / 3, gx0 + idx * lane * 0.85 - rnd.uniform(0, lane * 0.3))
        x1 = min(gx1 - fw * 2 / 3, x0 + rnd.uniform(lane * 1.1, lane * 1.5))
        secs = (x1 - x0) / rnd.uniform(28, 38) * 2
        delay = rnd.uniform(0, secs)
        lift = 40 if flies else 0
        y = GROUND_Y - fh / 2 - 4 - lift   # PMD frames put the ground point at the frame centre
        cls = f"p{idx}"
        css.append(f".{cls}{{animation:{cls} {secs:.2f}s linear -{delay:.2f}s infinite}}"
                   f"@keyframes {cls}{{0%{{transform:translate({x0:.0f}px,{y:.0f}px)}}"
                   f"50%{{transform:translate({x1:.0f}px,{y:.0f}px)}}100%{{transform:translate({x0:.0f}px,{y:.0f}px)}}}}"
                   f".{cls}r{{animation:face {secs:.2f}s step-end -{delay:.2f}s infinite}}"
                   f".{cls}l{{animation:face {secs:.2f}s step-end -{delay + secs / 2:.2f}s infinite}}"
                   f".{cls}w{{animation:walk{idx} {sp['cycle']:.2f}s steps({sp['frames']}) infinite}}"
                   f"@keyframes walk{idx}{{to{{transform:translateX(-{sp['iw']}px)}}}}")
        sh_rx = fw * 0.2
        body.append(f'<g class="{cls}">')
        shadow_dy = fh / 2 + 2 + lift
        body.append(f'<ellipse class="{"bobs" if flies else ""}" cx="{fw / 2}" cy="{shadow_dy}" rx="{sh_rx:.1f}" ry="5" fill="#000" opacity=".45"/>')
        body.append(f'<g class="{"bob" if flies else ""}">')
        for row, side in ((ROW_RIGHT, "r"), (ROW_LEFT, "l")):
            body.append(f'<svg class="{cls}{side}" width="{fw}" height="{fh}" viewBox="0 0 {sp["fw"]} {sp["fh"]}" overflow="hidden">'
                        f'<image class="{cls}w" href="{sp["uri"]}" x="0" y="{-row * sp["fh"]}" width="{sp["iw"]}" height="{sp["ih"]}" '
                        f'style="image-rendering:pixelated" preserveAspectRatio="none"/></svg>')
        body.append('</g></g>')
    css.append("@keyframes face{0%{opacity:1}50%{opacity:0}}")
    css.append(".bob{animation:bob 2.4s ease-in-out infinite}@keyframes bob{50%{transform:translateY(-8px)}}")
    css.append(".bobs{animation:bobs 2.4s ease-in-out infinite;transform-box:fill-box;transform-origin:center}"
               "@keyframes bobs{50%{transform:scale(.8);opacity:.3}}")

    font = font_css("".join(hud_texts) + ":0123456789,")
    css.insert(0, font + ".t{font-family:'P2P',ui-monospace,monospace;font-size:11px}.s{font-size:8px}")
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
           f'role="img" aria-label="{esc(LOGIN)}\'s Pokémon party walking on their contribution graph">'
           f'<style>{"".join(css)}</style>{"".join(body)}</svg>')
    with open(OUT, "w") as f:
        f.write(svg)
    print(f"wrote {OUT}: {len(svg) // 1024} KB · total={total} level={level} streak={streak}")


if __name__ == "__main__":
    if not TOKEN:
        sys.exit("GITHUB_TOKEN is required")
    import urllib.parse  # noqa: E402  (used by font_css)
    build()
