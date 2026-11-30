"""Builds assets/ui/activity.svg: contribution stats, streaks, a 3D contribution calendar and languages,
in the same design as the other README pieces (see build_readme_svgs.py).

Data: with GH_TOKEN set (the workflow passes METRICS_TOKEN, a classic token with read:user) it uses the
GraphQL API; without it, the public contribution graph pages. Both include private contributions,
because "Private contributions" is turned on for the profile.

Run:  python tools/build_activity_svg.py
"""
import datetime as dt
import json
import os
import re
import urllib.request

from build_readme_svgs import BG, CARD, MUTED, STROKE, TXT, TXT2, Svg, text_width

USER = "ehteshamaliii"
TOKEN = os.environ.get("GH_TOKEN", "").strip()
UA = {"User-Agent": "readme-activity-build"}


def get(url: str, data: bytes | None = None, headers: dict | None = None) -> bytes:
    req = urllib.request.Request(url, data=data, headers={**UA, **(headers or {})})
    return urllib.request.urlopen(req, timeout=60).read()


def graphql(query: str, variables: dict) -> dict:
    body = json.dumps({"query": query, "variables": variables}).encode()
    out = json.loads(get("https://api.github.com/graphql", body, {"Authorization": f"bearer {TOKEN}", "Content-Type": "application/json"}))
    if "errors" in out:
        raise RuntimeError(out["errors"])
    return out["data"]


# ---------------------------------------------------------------- data
def calendar_year(start: dt.date, end: dt.date) -> dict[dt.date, int]:
    if TOKEN:
        q = """query($u:String!,$f:DateTime!,$t:DateTime!){user(login:$u){contributionsCollection(from:$f,to:$t){
               contributionCalendar{weeks{contributionDays{date contributionCount}}}}}}"""
        d = graphql(q, {"u": USER, "f": f"{start}T00:00:00Z", "t": f"{end}T23:59:59Z"})
        weeks = d["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
        return {dt.date.fromisoformat(x["date"]): x["contributionCount"] for w in weeks for x in w["contributionDays"]}
    page = get(f"https://github.com/users/{USER}/contributions?from={start}&to={end}").decode()
    ids = {m.group(2): dt.date.fromisoformat(m.group(1)) for m in re.finditer(r'data-date="([\d-]+)"[^>]*id="([^"]+)"', page)}
    out = {d: 0 for d in ids.values()}
    for m in re.finditer(r'for="([^"]+)"[^>]*>(\d+) contributions? on', page):
        if m.group(1) in ids:
            out[ids[m.group(1)]] = int(m.group(2))
    return out


def joined() -> dt.date:
    if TOKEN:
        return dt.date.fromisoformat(graphql("query($u:String!){user(login:$u){createdAt}}", {"u": USER})["user"]["createdAt"][:10])
    return dt.date.fromisoformat(json.loads(get(f"https://api.github.com/users/{USER}"))["created_at"][:10])


def languages() -> list[tuple[str, str, int]]:
    sizes: dict[str, list] = {}
    if TOKEN:
        q = """query($u:String!){user(login:$u){repositories(first:100,ownerAffiliations:OWNER,isFork:false){nodes{
               languages(first:12){edges{size node{name color}}}}}}}"""
        for r in graphql(q, {"u": USER})["user"]["repositories"]["nodes"]:
            for e in r["languages"]["edges"]:
                sizes.setdefault(e["node"]["name"], [e["node"]["color"] or MUTED, 0])[1] += e["size"]
    else:
        colors = {"TypeScript": "#3178c6", "JavaScript": "#f1e05a", "Python": "#3572A5", "PHP": "#4F5D95", "CSS": "#663399", "HTML": "#e34c26"}
        for r in json.loads(get(f"https://api.github.com/users/{USER}/repos?per_page=100")):
            if r["fork"]:
                continue
            for name, size in json.loads(get(r["languages_url"])).items():
                sizes.setdefault(name, [colors.get(name, MUTED), 0])[1] += size
    return sorted(((n, c, s) for n, (c, s) in sizes.items()), key=lambda x: -x[2])


def profile_views() -> int | None:
    """The profile view count. Visits are counted by a 1-pixel hits.sh image at the end of the README;
    hits.sh has no read-only API, so reading the count here adds one view a day."""
    try:
        svg = get(f"https://hits.sh/github.com/{USER}.svg?extraCount=38").decode()
        nums = re.findall(r">\s*([\d,]+)\s*</text>", svg)
        return int(nums[-1].replace(",", "")) if nums else None
    except Exception:
        return None


def streaks(days: dict[dt.date, int], today: dt.date):
    """Weekends without contributions do not break a streak (same as the old exclude_days=Sat,Sun)."""
    best, best_span, start, cur = 0, None, None, None
    d = min(days)
    while d <= today:
        n = days.get(d, 0)
        if n > 0:
            start = start or d
            span = (d - start).days + 1
            if span > best:
                best, best_span = span, (start, d)
        elif d.weekday() < 5 and d != today:
            start = None
        d += dt.timedelta(days=1)
    if start:
        cur = ((today - start).days + 1, start)
    return best, best_span, cur


# ---------------------------------------------------------------- drawing
LEVELS = ["#16223b", "#9be9a8", "#40c463", "#30a14e", "#216e39"]  # GitHub's greens: lighter = fewer, deeper = more


def shade(hex_color: str, f: float) -> str:
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(c * f))) for c in (r, g, b))


def day(d: dt.date) -> str:
    return f"{d:%b} {d.day}"


def fmt_span(a: dt.date, b: dt.date) -> str:
    return f"{day(a)} – {day(b)}" + (f", {b.year}" if b.year != dt.date.today().year else "")


def build():
    today = dt.date.today()
    year_ago = today - dt.timedelta(days=364)
    since = joined()
    all_days: dict[dt.date, int] = {}
    for y in range(since.year, today.year + 1):
        all_days.update(calendar_year(dt.date(y, 1, 1), dt.date(y, 12, 31)))
    all_days = {d: n for d, n in all_days.items() if since <= d <= today}
    last_year = {d: all_days.get(d, 0) for d in (year_ago + dt.timedelta(days=i) for i in range(365))}
    total_year, total_all = sum(last_year.values()), sum(all_days.values())
    best, best_span, cur = streaks(all_days, today)
    top_day = max(last_year, key=last_year.get)
    langs = languages()

    W, H = 1280, 716
    alt = (f"GitHub activity: {total_year:,} contributions in the last year ({total_all:,} since {since:%B %Y}), "
           f"current streak {cur[0] if cur else 0} days, longest streak {best} days, busiest day {last_year[top_day]} contributions. "
           "Top languages: " + ", ".join(n for n, _, _ in langs[:6]) + ".")
    s = Svg(W, H, alt)
    s.add(f'<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="20" fill="{BG}" stroke="{STROKE}"/>')
    # one row of figures, divided by hairlines (no tiles)
    figures = [
        (f"{total_year:,}", "contributions this year", f"{total_all:,} since {since:%b %Y}"),
        (f"{cur[0] if cur else 0} days", "current streak", f"since {day(cur[1])}" if cur else ""),
        (f"{best} days", "longest streak", fmt_span(*best_span) if best_span else ""),
        (f"{last_year[top_day]}", "on the busiest day", f"{day(top_day)}, {top_day.year}"),
    ]
    views = profile_views()
    if views is not None:
        figures.append((f"{views:,}", "profile views", "updated daily"))
    fw = (W - 88) / len(figures)
    for i, (big, label, sub) in enumerate(figures):
        x = 44 + i * fw + (26 if i else 0)
        if i:
            s.add(f'<rect x="{44 + i * fw:.1f}" y="44" width="1" height="128" fill="{STROKE}"/>')
        s.text("SG7", x, 98, 44, big, TXT, ls=-1.5)
        s.text("OF4", x, 134, 18, label, TXT2)
        s.text("GM", x, 162, 13, sub, MUTED)
    s.add(f'<rect x="44" y="208" width="{W - 88}" height="1" fill="{STROKE}"/>')
    # 3D calendar (oblique): weeks run left to right, weekdays step back and up
    s.text("SG7", 44, 258, 24, "Contribution calendar", TXT, ls=-0.4)
    s.text("OF4", 44, 284, 17, "Private work is counted, without naming the repositories. Weekends don’t break a streak.", MUTED)
    start = year_ago - dt.timedelta(days=(year_ago.weekday() + 1) % 7)  # back to Sunday
    weeks = ((today - start).days // 7) + 1
    dx, dy, maxh = 7.0, -10.0, 112
    cw = (W - 44 - 44 - 6 * dx) / weeks  # weeks fill the full width
    ox, oy = 44, 494
    peak = max(max(last_year.values()), 1)
    q = sorted(n for n in last_year.values() if n > 0) or [1]
    cuts = [q[int(len(q) * p)] for p in (0.25, 0.5, 0.75)]

    def level(n):
        return 0 if n == 0 else 1 + sum(n > c for c in cuts)

    cells = []
    for wk in range(weeks):
        for wd in range(7):
            d = start + dt.timedelta(days=wk * 7 + wd)
            if d > today:
                continue
            cells.append((wk, wd, d, last_year.get(d, 0) if d >= year_ago else 0))
    # back rows first (Sunday at the back, depth 6), then left to right
    for wk, wd, d, n in sorted(cells, key=lambda c: (c[1], c[0])):
        depth = 6 - wd
        x = ox + wk * cw + depth * dx
        y = oy + depth * dy
        h = 3 + (n / peak) ** 0.6 * maxh if n else 3
        col = LEVELS[level(n)]
        w = cw - 3
        top = f"M{x:.1f} {y - h:.1f} l{dx:.1f} {dy:.1f} h{w:.1f} l{-dx:.1f} {-dy:.1f} z"
        front = f"M{x:.1f} {y - h:.1f} h{w:.1f} v{h:.1f} h{-w:.1f} z"
        side = f"M{x + w:.1f} {y - h:.1f} l{dx:.1f} {dy:.1f} v{h:.1f} l{-dx:.1f} {-dy:.1f} z"
        s.add(f'<path d="{front}" fill="{shade(col, 0.80)}"/><path d="{side}" fill="{shade(col, 0.62)}"/>'
              f'<path d="{top}" fill="{col}"><title>{n} on {d:%b %d, %Y}</title></path>')
    # month labels under the front row
    seen = set()
    for wk in range(weeks):
        d = start + dt.timedelta(days=wk * 7)
        if d.day <= 7 and (d.year, d.month) not in seen and wk < weeks - 1:
            seen.add((d.year, d.month))
            s.text("GM", ox + wk * cw, oy + 30, 13, d.strftime("%b"), MUTED)
    # legend
    lx = W - 44 - 5 * 22 - 44
    s.text("OF4", lx - 10, 258, 15, "less", MUTED, anchor="end")
    for i, c in enumerate(LEVELS):
        s.add(f'<rect x="{lx + i * 22}" y="245" width="16" height="16" rx="4" fill="{c}"/>')
    s.text("OF4", lx + 5 * 22 + 4, 258, 15, "more", MUTED)

    # languages
    ly = 582
    s.text("SG7", 44, ly, 24, "Languages", TXT, ls=-0.4)
    s.text("OF4", W - 44, ly, 17, "By code size, public repositories", MUTED, anchor="end")
    total = sum(x[2] for x in langs) or 1
    top = langs[:6]
    bx, bw, by = 44, W - 88, ly + 22
    s.add(f'<clipPath id="lb"><rect x="{bx}" y="{by}" width="{bw}" height="14" rx="7"/></clipPath>')
    s.add(f'<rect x="{bx}" y="{by}" width="{bw}" height="14" rx="7" fill="{CARD}"/>')
    cx = bx
    parts = [(n, c, sz / total) for n, c, sz in top]
    parts.append(("Other", MUTED, 1 - sum(p for _, _, p in parts)))
    s.add('<g clip-path="url(#lb)">')
    for n, c, p in parts:
        if p <= 0:
            continue
        s.add(f'<rect x="{cx:.1f}" y="{by}" width="{bw * p + 0.5:.1f}" height="14" fill="{c}"/>')
        cx += bw * p
    s.add("</g>")
    col_w = bw / 4
    for i, (n, c, p) in enumerate([x for x in parts if x[2] > 0][:8]):
        x = bx + (i % 4) * col_w
        y = by + 52 + (i // 4) * 32
        s.add(f'<circle cx="{x + 7}" cy="{y - 5}" r="6" fill="{c}"/>')
        s.text("OF6", x + 22, y, 18, n, TXT)
        s.text("GM", x + 22 + text_width("OF6", n, 18) + 10, y, 14, f"{p * 100:.1f}%", MUTED)

    s.save("activity.svg")
    print(f"last year {total_year}, all {total_all} since {since}, current {cur}, best {best} {best_span}, busiest {top_day} {last_year[top_day]}")


if __name__ == "__main__":
    build()
