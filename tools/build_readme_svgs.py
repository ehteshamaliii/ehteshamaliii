"""Builds the designed README pieces into assets/ui/.

GitHub READMEs cannot load fonts or CSS, so headings, cards and buttons are SVG images with the
fonts embedded (only the letters each image uses). Same look as assets/banner.svg:
navy, ember orange and indigo; Space Grotesk (titles), Outfit (text), Geist Mono (labels).

Run:  python tools/build_readme_svgs.py      (needs: pip install fonttools brotli)
"""
import base64
import html
import io
import pathlib
import urllib.request

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

ROOT = pathlib.Path(__file__).resolve().parent.parent
FONT_DIR = ROOT / "tools" / "fonts"
ICON_DIR = ROOT / "tools" / "icons"
OUT = ROOT / "assets" / "ui"

PHONE = "+92 305 4785597"  # phone and WhatsApp

# colours (same as the banner)
BG, CARD, STROKE = "#0a1222", "#0f1a30", "#24324d"
TXT, TXT2, MUTED = "#f4f7ff", "#c7d0e2", "#8b93a7"
EMBER, EMBER2, INDIGO = "#e15000", "#ff8a4c", "#a5b4fc"

# font faces: name -> (file, weight)
FACES = {
    "SG7": ("space-grotesk.woff2", 700),
    "SG5": ("space-grotesk.woff2", 500),
    "OF4": ("outfit.woff2", 400),
    "OF6": ("outfit.woff2", 600),
    "GM": ("geist-mono.woff2", 500),
}
_fonts: dict[str, TTFont] = {}


def face(name: str) -> TTFont:
    """A static instance of the face (variable fonts pinned to the weight)."""
    if name not in _fonts:
        file, weight = FACES[name]
        f = TTFont(FONT_DIR / file)
        if "fvar" in f:
            axes = {a.axisTag for a in f["fvar"].axes}
            f = instancer.instantiateVariableFont(f, {"wght": weight} if "wght" in axes else {})
        f.flavor = None
        _fonts[name] = f
    return _fonts[name]


def text_width(name: str, text: str, size: float, ls: float = 0) -> float:
    f = face(name)
    cmap, hmtx, upm = f.getBestCmap(), f["hmtx"], f["head"].unitsPerEm
    w = sum(hmtx[cmap.get(ord(c), cmap.get(32))][0] for c in text) * size / upm
    return w + ls * max(len(text) - 1, 0)


def wrap(name: str, text: str, size: float, max_w: float) -> list[str]:
    lines, cur = [], ""
    for word in text.split():
        trial = f"{cur} {word}".strip()
        if cur and text_width(name, trial, size) > max_w:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    return lines + ([cur] if cur else [])


class Svg:
    """Collects the text per face so only the used letters get embedded."""

    def __init__(self, w: int, h: int, title: str):
        self.w, self.h, self.title = w, h, title
        self.parts: list[str] = []
        self.used: dict[str, set[str]] = {}
        self.defs: list[str] = []
        self.css: list[str] = []

    def add(self, s: str):
        self.parts.append(s)

    def text(self, name, x, y, size, text, fill, anchor="start", ls=0, extra=""):
        self.used.setdefault(name, set()).update(text)
        ls_attr = f' letter-spacing="{ls}"' if ls else ""
        self.add(
            f'<text x="{x:.1f}" y="{y:.1f}" font-family="{name}" font-size="{size}" fill="{fill}" '
            f'text-anchor="{anchor}"{ls_attr}{extra}>{html.escape(text, quote=False)}</text>'
        )

    def font_css(self) -> str:
        out = []
        for name, chars in sorted(self.used.items()):
            buf = io.BytesIO()
            face(name).save(buf)
            f = TTFont(io.BytesIO(buf.getvalue()))
            opts = subset.Options()
            opts.flavor = "woff2"
            opts.layout_features = ["kern", "liga"]
            sub = subset.Subsetter(opts)
            sub.populate(unicodes={ord(c) for c in chars | {" "}})
            sub.subset(f)
            buf = io.BytesIO()
            f.flavor = "woff2"
            f.save(buf)
            b64 = base64.b64encode(buf.getvalue()).decode()
            out.append(f'@font-face{{font-family:"{name}";src:url(data:font/woff2;base64,{b64}) format("woff2");}}')
        return "\n".join(out)

    def render(self) -> str:
        t = html.escape(self.title)
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" viewBox="0 0 {self.w} {self.h}" role="img" aria-label="{t}">\n'
            f"<title>{t}</title>\n<defs>\n<style>\n{self.font_css()}\n"
            "@keyframes pu{0%,100%{opacity:.45}50%{opacity:1}}.pulse{animation:pu 2.4s ease-in-out infinite}\n"
            + "\n".join(self.css)
            + "\n</style>\n"
            + "\n".join(self.defs)
            + "\n</defs>\n"
            + "\n".join(self.parts)
            + "\n</svg>\n"
        )

    def save(self, file: str):
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / file).write_text(self.render(), encoding="utf-8")
        print(f"{file:28} {len(self.render()) / 1024:7.1f} KB")


def ember_gradient(svg: Svg, gid="eg", x2="100%"):
    svg.defs.append(
        f'<linearGradient id="{gid}" x1="0" y1="0" x2="{x2}" y2="0">'
        f'<stop offset="0" stop-color="{EMBER}"/><stop offset=".55" stop-color="{EMBER2}"/><stop offset="1" stop-color="{INDIGO}"/></linearGradient>'
    )


def dot_grid(svg: Svg, x, y, w, h, pid="dots"):
    svg.defs.append(
        f'<pattern id="{pid}" width="18" height="18" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1.3" fill="{STROKE}"/></pattern>'
        f'<linearGradient id="{pid}f" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#fff" stop-opacity="1"/></linearGradient>'
        f'<mask id="{pid}m"><rect x="{x}" y="{y}" width="{w}" height="{h}" fill="url(#{pid}f)"/></mask>'
    )
    svg.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="url(#{pid})" mask="url(#{pid}m)"/>')


# ---------------------------------------------------------------- section headings
def heading(num: str, title: str, tag: str):
    s = Svg(1280, 116, f"{num}. {title}")
    ember_gradient(s)
    s.add(f'<rect x="1" y="1" width="1278" height="114" rx="18" fill="{BG}" stroke="{STROKE}"/>')
    dot_grid(s, 640, 14, 620, 88)
    s.text("SG7", 44, 76, 50, num, "url(#eg)", ls=-1)
    nx = 44 + text_width("SG7", num, 50, -1) + 26
    s.add(f'<rect x="{nx:.1f}" y="34" width="2" height="48" rx="1" fill="{STROKE}"/>')
    tx = nx + 28
    s.text("SG7", tx, 74, 42, title, TXT, ls=-1)
    tw = text_width("SG7", title, 42, -1)
    s.add(f'<rect x="{tx:.1f}" y="90" width="{tw:.1f}" height="3" rx="1.5" fill="url(#eg)"/>')
    s.add(f'<circle class="pulse" cx="{1236 - text_width("GM", tag, 18) - 18:.1f}" cy="62" r="5" fill="{EMBER}"/>')
    s.text("GM", 1236, 68, 18, tag, MUTED, anchor="end")
    s.save(f"h-{num}.svg")


# ---------------------------------------------------------------- contact buttons
# line icons on a 24 x 24 grid (Lucide shapes), drawn white inside the button's circle
ICONS = {
    "mail": '<rect x="2" y="4" width="20" height="16" rx="2"/><path d="m22 7-8.97 5.7a1.94 1.94 0 0 1-2.06 0L2 7"/>',
    "phone": '<path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72 12.84 12.84 0 0 0 .7 2.81 2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45 12.84 12.84 0 0 0 2.81.7A2 2 0 0 1 22 16.92z"/>',
    "chat": '<path d="M7.9 20A9 9 0 1 0 4 16.1L2 22Z"/><path d="M8.5 9.5c.5 2.5 3.5 5.5 6 6l1.2-1.2-2-1-1 .8a5 5 0 0 1-2.8-2.8l.8-1-1-2Z"/>',
}


def button(file, label, sub, mark, color, alt, width=272, icon=None):
    s = Svg(width, 72, alt)
    s.add(f'<rect x="1" y="1" width="{width - 2}" height="70" rx="35" fill="{CARD}" stroke="{STROKE}"/>')
    s.add(f'<circle cx="36" cy="36" r="22" fill="{color}"/>')
    if icon:
        s.add(f'<g transform="translate(36 36) scale(.82) translate(-12 -12)" fill="none" stroke="#fff" stroke-width="2.2" '
              f'stroke-linecap="round" stroke-linejoin="round">{ICONS[icon]}</g>')
    else:
        s.text("SG7", 36, 43, 19 if len(mark) < 3 else 15, mark, "#ffffff", anchor="middle", ls=-0.5)
    s.text("SG7", 72, 34, 23, label, TXT, ls=-0.3)
    s.text("GM", 72, 56, 15, sub, MUTED)
    # arrow
    s.add(f'<g transform="translate({width - 36} 36)" stroke="{EMBER}" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" fill="none">'
          '<path d="M-6 6 L6 -6"/><path d="M-3 -6 H6 V3"/></g>')
    s.save(file)


def place_chip():
    s = Svg(272, 72, "Based in Islamabad, Pakistan (UTC+5), working remotely")
    s.add(f'<rect x="1" y="1" width="270" height="70" rx="35" fill="{BG}" stroke="{STROKE}" stroke-dasharray="5 5"/>')
    # pin
    s.add(f'<g transform="translate(36 36)"><path d="M0 14 C-9 3 -11 -1 -11 -5 A11 11 0 0 1 11 -5 C11 -1 9 3 0 14 Z" fill="{INDIGO}"/><circle cx="0" cy="-5" r="4" fill="{BG}"/></g>')
    s.text("SG7", 72, 34, 23, "Islamabad, PK", TXT, ls=-0.3)
    s.text("GM", 72, 56, 15, "UTC+5 · remote", MUTED)
    s.save("btn-place.svg")


# ---------------------------------------------------------------- what I do
WHAT = [
    ("01", "Lead products", "Full stack products, internal platforms and client websites at Allure Digital, from the technical plan to production."),
    ("02", "Business software", "Finance, CRM, ERP, HR, payroll, invoicing, property, dispatch and compliance systems."),
    ("03", "AI automation", "n8n workflows, Grok and xAI bots, LLM integrations and AI-assisted content and SEO tooling."),
    ("04", "CMS platforms", "Custom WordPress themes and plugins, plus AVAULT, a headless CMS that runs many of our client sites."),
    ("05", "Delivery at scale", None),
    ("06", "DevOps", "AWS and Linux servers with Nginx, PM2 and Docker, plus the CI/CD behind 1001 ToolBox, Brothers Fix, Manhattan Lead and 98 Clean Teams."),
]


def what_i_do():
    alt = "What I do: " + "; ".join(f"{t}: {d}" for _, t, d in WHAT if d) + "; Delivery at scale: 50+ production websites and 400+ localized service and landing pages."
    cw, ch, gap = 413, 292, 20
    s = Svg(1280, ch * 2 + gap, alt)
    ember_gradient(s)
    for i, (num, title, desc) in enumerate(WHAT):
        x, y = (i % 3) * (cw + gap) + 1, (i // 3) * (ch + gap) + 1
        special = desc is None
        s.add(f'<rect x="{x}" y="{y}" width="{cw - 2}" height="{ch - 2}" rx="20" fill="{CARD if not special else BG}" stroke="{STROKE}"/>')
        s.add(f'<rect x="{x + 32}" y="{y}" width="56" height="3" rx="1.5" fill="url(#eg)"/>')
        s.text("GM", x + 32, y + 48, 15, num, EMBER)
        s.text("SG7", x + 32, y + 92, 30, title, TXT, ls=-0.6)
        if special:
            for j, (big, small) in enumerate([("50+", "production websites"), ("400+", "localized service pages")]):
                bx = x + 32 + j * 180
                s.text("SG7", bx, y + 196, 70, big, "url(#eg)", ls=-2)
                s.text("OF4", bx, y + 234, 19, small, TXT2)
        else:
            for k, line in enumerate(wrap("OF4", desc, 21, cw - 64)):
                s.text("OF4", x + 32, y + 142 + k * 31, 21, line, TXT2)
    s.save("what-i-do.svg")


# ---------------------------------------------------------------- tech stack
STACK = [
    ("Front end", "nextjs,react,ts,js,vue,tailwind,bootstrap,vite,threejs", ["GSAP", "Expo / React Native"]),
    ("Back end & AI", "nodejs,express,php,laravel,py,fastapi,django,flask,mongodb,mysql,prisma,redis", ["n8n", "OpenAI", "Grok / xAI", "Claude"]),
    ("DevOps & delivery", "aws,nginx,docker,linux,git,githubactions,wordpress,electron", ["PM2", "CI/CD", "Server management", "Technical SEO"]),
]
ICON_NAMES = {"nextjs": "Next.js", "react": "React", "ts": "TypeScript", "js": "JavaScript", "vue": "Vue", "tailwind": "Tailwind CSS",
              "bootstrap": "Bootstrap", "vite": "Vite", "threejs": "Three.js", "nodejs": "Node.js", "express": "Express", "php": "PHP",
              "laravel": "Laravel", "py": "Python", "fastapi": "FastAPI", "django": "Django", "flask": "Flask", "mongodb": "MongoDB",
              "mysql": "MySQL", "prisma": "Prisma", "redis": "Redis", "aws": "AWS", "nginx": "Nginx", "docker": "Docker", "linux": "Linux",
              "git": "Git", "githubactions": "GitHub Actions", "wordpress": "WordPress", "electron": "Electron"}


def icon(name: str) -> str:
    ICON_DIR.mkdir(parents=True, exist_ok=True)
    p = ICON_DIR / f"{name}.svg"
    if not p.exists():
        req = urllib.request.Request(f"https://skillicons.dev/icons?i={name}", headers={"User-Agent": "readme-build"})
        p.write_bytes(urllib.request.urlopen(req, timeout=30).read())
    return base64.b64encode(p.read_bytes()).decode()


def stack():
    size, gap, left, pad = 66, 14, 300, 30
    per_row = (1280 - left - pad + gap) // (size + gap)
    cards, y = [], 1
    for title, ids, chips in STACK:
        ids = ids.split(",")
        rows = -(-len(ids) // per_row)
        h = pad + rows * (size + gap) - gap + 18 + 34 + pad
        cards.append((y, h, title, ids, chips))
        y += h + 16
    alt = "Tech stack. " + " ".join(f"{t}: {', '.join(ICON_NAMES[i] for i in ids.split(','))}, {', '.join(c)}." for t, ids, c in STACK)
    s = Svg(1280, y - 15, alt)
    ember_gradient(s)
    for n, (y, h, title, ids, chips) in enumerate(cards, 1):
        s.add(f'<rect x="1" y="{y}" width="1278" height="{h}" rx="20" fill="{CARD}" stroke="{STROKE}"/>')
        s.add(f'<rect x="1" y="{y + 28}" width="3" height="56" rx="1.5" fill="url(#eg)"/>')
        s.text("GM", 34, y + 46, 14, f"0{n} / {len(ids) + len(chips)} tools", EMBER)
        for k, line in enumerate(wrap("SG7", title, 27, left - 60)):
            s.text("SG7", 34, y + 82 + k * 32, 27, line, TXT, ls=-0.5)
        for i, name in enumerate(ids):
            ix = left + (i % per_row) * (size + gap)
            iy = y + pad + (i // per_row) * (size + gap)
            s.add(f'<image x="{ix}" y="{iy}" width="{size}" height="{size}" href="data:image/svg+xml;base64,{icon(name)}"><title>{ICON_NAMES[name]}</title></image>')
        cy = y + h - pad - 34
        cx = left
        for c in chips:
            w = text_width("GM", c, 14) + 30
            s.add(f'<rect x="{cx}" y="{cy}" width="{w:.1f}" height="34" rx="17" fill="{BG}" stroke="{STROKE}"/>')
            s.text("GM", cx + 15, cy + 22, 14, c, TXT2)
            cx += w + 10
    s.save("stack.svg")


# ---------------------------------------------------------------- experience timeline
JOBS = [
    ("Aug 2025", "now", "Manager Software Developer", "Allure Digital · Remote, NJ, US"),
    ("Sep 2024", "Aug 2025", "Senior Executive Web Developer", "Allure Digital · Remote, NJ, US"),
    ("2024", "now", "Independent Web Developer", "Upwork · 5.0 rating"),
    ("Jan 2024", "Sep 2024", "Senior Full Stack Developer", "Dynamics Solutions · Islamabad"),
    ("Feb 2022", "Dec 2023", "Backend Developer", "BigBookCloud · Islamabad"),
    ("Mar 2018", "Jan 2022", "Graphic Designer", "Elaan Marketing · Islamabad"),
    ("Aug 2016", "Mar 2018", "Junior Front End Developer", "Techcity · Lahore"),
]


def experience():
    row, top = 100, 46
    alt = "Experience: " + "; ".join(f"{a} to {b}: {r}, {c}" for a, b, r, c in JOBS)
    s = Svg(1280, top * 2 + row * (len(JOBS) - 1) + 30, alt)
    ember_gradient(s)
    s.defs.append(f'<linearGradient id="vl" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{EMBER}"/><stop offset=".35" stop-color="{INDIGO}"/><stop offset="1" stop-color="{STROKE}"/></linearGradient>')
    s.add(f'<rect x="1" y="1" width="1278" height="{s.h - 2}" rx="20" fill="{BG}" stroke="{STROKE}"/>')
    dot_grid(s, 760, 20, 500, s.h - 40, "dg2")
    lx = 330
    s.add(f'<rect x="{lx - 1}" y="{top + 10}" width="2" height="{row * (len(JOBS) - 1)}" fill="url(#vl)"/>')
    for i, (a, b, role, where) in enumerate(JOBS):
        y = top + 16 + i * row
        current = b == "now"
        s.text("GM", lx - 34, y + 5, 18, f"{a} – {b}", EMBER2 if current else MUTED, anchor="end")
        if current:
            s.add(f'<circle class="pulse" cx="{lx}" cy="{y - 1}" r="13" fill="{EMBER}" opacity=".35"/>')
            s.add(f'<circle cx="{lx}" cy="{y - 1}" r="7" fill="{EMBER}"/>')
        else:
            s.add(f'<circle cx="{lx}" cy="{y - 1}" r="6" fill="{BG}" stroke="{INDIGO}" stroke-width="2.5"/>')
        s.text("SG7", lx + 36, y + 8, 29, role, TXT, ls=-0.5)
        s.text("OF4", lx + 36, y + 40, 20, where, TXT2)
        if current:
            px = lx + 36 + text_width("SG7", role, 29, -0.5) + 16
            s.add(f'<rect x="{px:.1f}" y="{y - 14}" width="62" height="26" rx="13" fill="{EMBER}" fill-opacity=".14" stroke="{EMBER}" stroke-opacity=".6"/>')
            s.text("GM", px + 31, y + 4, 13, "now", EMBER2, anchor="middle")
    s.save("experience.svg")


# ---------------------------------------------------------------- call to action
def cta():
    s = Svg(1280, 300, f"Let's build something. Open to product engineering, technical leadership and freelance work. Email theehteshamali@gmail.com, phone or WhatsApp {PHONE}")
    ember_gradient(s)
    s.defs.append(f'<radialGradient id="glow" cx=".12" cy="1" r=".9"><stop offset="0" stop-color="{EMBER}" stop-opacity=".38"/><stop offset=".5" stop-color="{EMBER}" stop-opacity=".06"/><stop offset="1" stop-color="{EMBER}" stop-opacity="0"/></radialGradient>'
                  f'<radialGradient id="glow2" cx=".95" cy="0" r=".7"><stop offset="0" stop-color="{INDIGO}" stop-opacity=".22"/><stop offset="1" stop-color="{INDIGO}" stop-opacity="0"/></radialGradient>'
                  '<clipPath id="cc"><rect x="1" y="1" width="1278" height="298" rx="22"/></clipPath>')
    s.add(f'<g clip-path="url(#cc)"><rect width="1280" height="300" fill="{BG}"/><rect width="1280" height="300" fill="url(#glow)"/><rect width="1280" height="300" fill="url(#glow2)"/></g>')
    dot_grid(s, 760, 24, 500, 252, "dg3")
    s.add(f'<rect x="1" y="1" width="1278" height="298" rx="22" fill="none" stroke="{STROKE}"/>')
    s.add(f'<circle class="pulse" cx="64" cy="72" r="5" fill="{EMBER}"/>')
    s.text("GM", 80, 77, 16, "open to work", EMBER2)
    s.text("SG7", 58, 150, 62, "Let’s build something.", TXT, ls=-2)
    s.text("OF4", 60, 192, 22, "Product engineering, technical leadership and freelance work.", TXT2)
    label = "theehteshamali@gmail.com"
    w = text_width("SG7", label, 20) + 84
    s.add(f'<rect x="60" y="216" width="{w:.1f}" height="50" rx="25" fill="url(#eg)"/>')
    s.text("SG7", 86, 248, 20, label, "#ffffff", ls=-0.2)
    s.add(f'<g transform="translate({60 + w - 32:.1f} 241)" stroke="#fff" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" fill="none"><path d="M-6 6 L6 -6"/><path d="M-3 -6 H6 V3"/></g>')
    # phone / WhatsApp pill beside the email
    px = 60 + w + 14
    plabel = f"{PHONE}  ·  phone & WhatsApp"
    pw = text_width("SG5", plabel, 19) + 76
    s.add(f'<rect x="{px:.1f}" y="217" width="{pw:.1f}" height="48" rx="24" fill="{CARD}" stroke="{STROKE}"/>')
    s.add(f'<g transform="translate({px + 30:.1f} 241) scale(.78) translate(-12 -12)" fill="none" stroke="{EMBER2}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">{ICONS["phone"]}</g>')
    s.text("SG5", px + 54, 248, 19, plabel, TXT)
    s.save("cta.svg")


if __name__ == "__main__":
    for args in [("01", "What I do", "// what-i-do"), ("02", "Tech stack", "// stack.json"), ("03", "Products I’ve built", "// shipped"),
                 ("04", "Websites", "// 50+ live"), ("05", "Experience", "// 9+ years"), ("06", "GitHub activity", "// private work counted")]:
        heading(*args)
    w = int(max(text_width("GM", t, 15) for t in ("theehteshamali@gmail.com", PHONE)) + 72 + 64)
    button("btn-email.svg", "Email", "theehteshamali@gmail.com", "", EMBER, "Email theehteshamali@gmail.com", w, "mail")
    button("btn-phone.svg", "Phone", PHONE, "", "#6366f1", f"Call {PHONE}", w, "phone")
    button("btn-whatsapp.svg", "WhatsApp", PHONE, "", "#25D366", f"WhatsApp {PHONE}", w, "chat")
    button("btn-linkedin.svg", "LinkedIn", "ehteshamaliii", "in", "#0A66C2", "LinkedIn: ehteshamaliii")
    button("btn-behance.svg", "Behance", "design portfolio", "Be", "#1769FF", "Behance: design portfolio")
    button("btn-upwork.svg", "Upwork", "5.0 rating", "Up", "#14A800", "Upwork: 5.0 rating")
    place_chip()
    what_i_do()
    stack()
    experience()
    cta()
