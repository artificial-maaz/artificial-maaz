#!/usr/bin/env python3
"""
Generate self-owned stat SVGs from the GitHub GraphQL API, in the
brown / beige profile palette. No third-party image services, so nothing
can rate-limit or go dark.

Env:
  GH_TOKEN  GitHub token (Actions GITHUB_TOKEN, or a PAT for private stats)
  GH_USER   GitHub login (default: artificial-maaz)
  GH_NAME   display name for the graph title (default: Maaz)

Writes: assets/stats-streak.svg, assets/stats-graph.svg
"""
import os
import json
import datetime as dt
import urllib.request

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")

QUERY = """
query($login:String!){
  user(login:$login){
    contributionsCollection{
      contributionCalendar{
        totalContributions
        weeks{ contributionDays{ contributionCount date } }
      }
    }
  }
}
"""

# ── palette ──────────────────────────────────────────────────────────────
BG = "#100d0a"        # card surface (near-black chocolate)
BORDER = "#2a2219"
GRID = "#2a2219"
BEIGE = "#e8dcc4"     # primary text, line, snake
TAN = "#a08660"       # labels, ring
MUTED = "#7a6a55"     # dates, axis ticks
FONT = "'Segoe UI',Ubuntu,'Helvetica Neue',Arial,sans-serif"


# ── data ─────────────────────────────────────────────────────────────────
def gql(token, user):
    body = json.dumps({"query": QUERY, "variables": {"login": user}}).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        headers={
            "Authorization": "bearer " + token,
            "Content-Type": "application/json",
            "User-Agent": user,
        },
    )
    with urllib.request.urlopen(req) as r:
        payload = json.load(r)
    if "errors" in payload:
        raise SystemExit(payload["errors"])
    return payload["data"]["user"]


def compute(user):
    cal = user["contributionsCollection"]["contributionCalendar"]
    days = [
        (dt.date.fromisoformat(d["date"]), d["contributionCount"])
        for w in cal["weeks"] for d in w["contributionDays"]
    ]
    days.sort()

    # longest streak (with its date range)
    longest, l_start, l_end = 0, None, None
    run, r_start = 0, None
    for day, n in days:
        if n > 0:
            if run == 0:
                r_start = day
            run += 1
            if run > longest:
                longest, l_start, l_end = run, r_start, day
        else:
            run = 0

    # current streak: today with zero contributions doesn't break it yet
    tail = list(days)
    if tail and tail[-1][1] == 0:
        tail.pop()
    current, c_start = 0, None
    c_end = tail[-1][0] if tail else None
    for day, n in reversed(tail):
        if n == 0:
            break
        current += 1
        c_start = day

    # weekly totals for the year graph
    weekly = [
        (dt.date.fromisoformat(w["contributionDays"][0]["date"]),
         sum(d["contributionCount"] for d in w["contributionDays"]))
        for w in cal["weeks"]
    ]

    return {
        "total": cal["totalContributions"],
        "first": days[0][0] if days else None,
        "current": current,
        "c_range": (c_start, c_end) if current else (days[-1][0], None),
        "longest": longest,
        "l_range": (l_start, l_end),
        "weekly": weekly,
    }


# ── helpers ──────────────────────────────────────────────────────────────
def fmt(d, year=False):
    if d is None:
        return ""
    s = f"{d.strftime('%b')} {d.day}"
    return f"{s}, {d.year}" if year else s


def fmt_range(a, b):
    if a is None:
        return ""
    if b is None or a == b:
        return fmt(a)
    return f"{fmt(a)} - {fmt(b)}"


def svg_open(w, h):
    return (
        f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
        f'xmlns="http://www.w3.org/2000/svg" font-family="{FONT}">'
        f'<rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" rx="10" '
        f'fill="{BG}" stroke="{BORDER}"/>'
    )


def text(x, y, s, size, fill, weight=400, anchor="middle", extra=""):
    return (f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
            f'fill="{fill}" text-anchor="{anchor}"{extra}>{s}</text>')


# ── streak card ──────────────────────────────────────────────────────────
FLAME = ("M0 -11 C3 -6 7 -3 7 2 C7 6.5 4 9 0 9 C-4 9 -7 6.5 -7 2 "
         "C-7 -1 -5 -3 -4 -5 C-3.5 -2.5 -2 -1 -1 -1 C-1 -5 -1 -8 0 -11 Z")


def streak_card(s):
    w, h = 800, 200
    cols = [w / 6, w / 2, 5 * w / 6]
    o = [svg_open(w, h)]

    # dividers
    for x in (w / 3, 2 * w / 3):
        o.append(f'<line x1="{x}" y1="28" x2="{x}" y2="{h-28}" stroke="{BORDER}" stroke-width="1"/>')

    # total contributions
    x = cols[0]
    o.append(text(x, 88, f'{s["total"]:,}', 32, BEIGE, 700))
    o.append(text(x, 122, "Total Contributions", 15, TAN))
    since = fmt(s["first"], year=True)
    o.append(text(x, 150, f"{since} - Present", 12, MUTED))

    # current streak (ring + flame)
    x, cy, r = cols[1], 78, 40
    o.append(f'<circle cx="{x}" cy="{cy}" r="{r}" fill="none" stroke="{TAN}" stroke-width="5"/>')
    # knock out a gap at 12 o'clock for the flame
    o.append(f'<circle cx="{x}" cy="{cy-r}" r="12" fill="{BG}"/>')
    o.append(f'<path d="{FLAME}" transform="translate({x} {cy-r-1})" fill="{BG}" '
             f'stroke="{BEIGE}" stroke-width="2" stroke-linejoin="round"/>')
    o.append(text(x, cy + 11, s["current"], 30, BEIGE, 700))
    o.append(text(x, 146, "Current Streak", 15, BEIGE, 700))
    o.append(text(x, 172, fmt_range(*s["c_range"]), 12, MUTED))

    # longest streak
    x = cols[2]
    o.append(text(x, 88, s["longest"], 32, BEIGE, 700))
    o.append(text(x, 122, "Longest Streak", 15, TAN))
    o.append(text(x, 150, fmt_range(*s["l_range"]), 12, MUTED))

    o.append("</svg>")
    return "".join(o)


# ── year graph ───────────────────────────────────────────────────────────
def nice_max(v):
    if v <= 4:
        return 4
    for step in (1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000):
        if v / step <= 5:
            return step * (-(-v // step))
    return v


def smooth_path(pts):
    """Monotone cubic (Fritsch-Carlson): smooth, never overshoots below 0."""
    n = len(pts)
    if n < 2:
        return ""
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    d = [(ys[i+1] - ys[i]) / (xs[i+1] - xs[i]) for i in range(n - 1)]
    m = [d[0]] + [0.0] * (n - 2) + [d[-1]]
    for i in range(1, n - 1):
        m[i] = 0.0 if d[i-1] * d[i] <= 0 else (d[i-1] + d[i]) / 2
    for i in range(n - 1):
        if d[i] == 0:
            m[i] = m[i+1] = 0.0
            continue
        a, b = m[i] / d[i], m[i+1] / d[i]
        t = a * a + b * b
        if t > 9:
            k = 3 / t ** 0.5
            m[i], m[i+1] = k * a * d[i], k * b * d[i]
    out = [f"M{xs[0]:.1f} {ys[0]:.1f}"]
    for i in range(n - 1):
        h = xs[i+1] - xs[i]
        out.append(
            f"C{xs[i]+h/3:.1f} {ys[i]+m[i]*h/3:.1f} "
            f"{xs[i+1]-h/3:.1f} {ys[i+1]-m[i+1]*h/3:.1f} "
            f"{xs[i+1]:.1f} {ys[i+1]:.1f}"
        )
    return " ".join(out)


def year_graph(s, name):
    w, h = 800, 330
    L, R, T, B = 62, 24, 62, 62
    pw, ph = w - L - R, h - T - B
    weekly = s["weekly"]
    vmax = nice_max(max((v for _d, v in weekly), default=0))
    n = len(weekly)

    def px(i):
        return L + pw * i / max(n - 1, 1)

    def py(v):
        return T + ph * (1 - v / vmax)

    o = [svg_open(w, h)]
    o.append(text(w / 2, 36, f"{name}'s Contribution Graph", 16, BEIGE, 700))

    # horizontal grid + y ticks
    steps = 5 if vmax % 5 == 0 else 4
    for k in range(steps + 1):
        v = vmax * k / steps
        y = py(v)
        o.append(f'<line x1="{L}" y1="{y:.1f}" x2="{L+pw}" y2="{y:.1f}" '
                 f'stroke="{GRID}" stroke-dasharray="3 3"/>')
        o.append(text(L - 10, y + 4, f"{v:g}", 11, TAN, anchor="end"))

    # month labels at the first week starting in each month
    seen = set()
    for i, (d, _v) in enumerate(weekly):
        key = (d.year, d.month)
        if i == 0 or key in seen:
            seen.add(key)
            continue
        seen.add(key)
        x = px(i)
        o.append(f'<line x1="{x:.1f}" y1="{T}" x2="{x:.1f}" y2="{T+ph}" '
                 f'stroke="{GRID}" stroke-dasharray="3 3"/>')
        o.append(text(x, T + ph + 20, d.strftime("%b"), 11, TAN))

    # axis titles
    o.append(text(w / 2, h - 14, "Weeks", 11, TAN))
    o.append(text(20, T + ph / 2, "Contributions", 11, TAN,
                  extra=f' transform="rotate(-90 20 {T + ph / 2})"'))

    pts = [(px(i), py(v)) for i, (_d, v) in enumerate(weekly)]
    line = smooth_path(pts)
    if line:
        o.append(
            '<defs><linearGradient id="fill" x1="0" y1="0" x2="0" y2="1">'
            f'<stop offset="0" stop-color="{BEIGE}" stop-opacity="0.18"/>'
            f'<stop offset="1" stop-color="{BEIGE}" stop-opacity="0"/>'
            '</linearGradient></defs>'
        )
        o.append(f'<path d="{line} L{pts[-1][0]:.1f} {T+ph} L{pts[0][0]:.1f} {T+ph} Z" '
                 f'fill="url(#fill)"/>')
        o.append(f'<path d="{line}" fill="none" stroke="{BEIGE}" stroke-width="2.5" '
                 f'stroke-linecap="round" stroke-linejoin="round"/>')
        for x, y in pts:
            o.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.8" fill="{BEIGE}"/>')

    o.append("</svg>")
    return "".join(o)


def write_all(s, name):
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "stats-streak.svg"), "w") as f:
        f.write(streak_card(s))
    with open(os.path.join(OUT, "stats-graph.svg"), "w") as f:
        f.write(year_graph(s, name))


def main():
    user = os.environ.get("GH_USER", "artificial-maaz")
    name = os.environ.get("GH_NAME", "Maaz")
    s = compute(gql(os.environ["GH_TOKEN"], user))
    write_all(s, name)
    print("wrote stats:", s["total"], "contributions,",
          s["current"], "current,", s["longest"], "longest")


if __name__ == "__main__":
    main()
