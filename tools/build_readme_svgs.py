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
# blues from the banner ribbon (assets/banner.svg), no gradients
BLUE, BLUE_LIGHT, BLUE_DEEP, INDIGO = "#7891b4", "#98adc7", "#425b87", "#a5b4fc"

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
            ""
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


# ---------------------------------------------------------------- section headings
def heading(file: str, title: str, note: str):
    """A plain title bar: the title carries the weight, a short factual note sits on the right."""
    s = Svg(1280, 104, title)
    s.add(f'<rect x="1" y="1" width="1278" height="102" rx="18" fill="{BG}" stroke="{STROKE}"/>')
    s.text("SG7", 44, 66, 40, title, TXT, ls=-1)
    s.text("OF4", 1236, 64, 20, note, MUTED, anchor="end")
    s.save(file)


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
    s.text("SG7", 72, 33, 22, label, TXT, ls=-0.3)
    s.text("OF4", 72, 55, 16, sub, MUTED)
    s.add(f'<g transform="translate({width - 36} 36)" stroke="{BLUE_LIGHT}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" fill="none">'
          '<path d="M-6 6 L6 -6"/><path d="M-3 -6 H6 V3"/></g>')
    s.save(file)


def place_chip():
    s = Svg(272, 72, "Based in Islamabad, Pakistan (UTC+5), working remotely")
    s.add(f'<rect x="1" y="1" width="270" height="70" rx="35" fill="{BG}" stroke="{STROKE}"/>')
    s.add(f'<g transform="translate(36 36)"><path d="M0 14 C-9 3 -11 -1 -11 -5 A11 11 0 0 1 11 -5 C11 -1 9 3 0 14 Z" fill="{BLUE}"/><circle cx="0" cy="-5" r="4" fill="{BG}"/></g>')
    s.text("SG7", 72, 33, 22, "Islamabad, PK", TXT, ls=-0.3)
    s.text("OF4", 72, 55, 16, "UTC+5 · remote", MUTED)
    s.save("btn-place.svg")


# ---------------------------------------------------------------- what I do: one list, title left, detail right
WHAT = [
    ("Lead products", "Full stack products, internal platforms and client websites at Allure Digital, from the technical plan to production."),
    ("Business software", "Finance, CRM, ERP, HR, payroll, invoicing, property, dispatch and compliance systems."),
    ("AI automation", "n8n workflows, Grok and xAI bots, LLM integrations and AI-assisted content and SEO tooling."),
    ("CMS platforms", "Custom WordPress themes and plugins, plus AVAULT, a headless CMS that runs many of our client sites."),
    ("Delivery at scale", "50+ production websites and 400+ localized service and landing pages."),
    ("DevOps", "AWS and Linux servers with Nginx, PM2 and Docker, plus the CI/CD behind 1001 ToolBox, Brothers Fix, Manhattan Lead and 98 Clean Teams."),
]


def what_i_do():
    alt = "What I do: " + "; ".join(f"{t}: {d}" for t, d in WHAT)
    left, col, right, pad, lh = 44, 420, 1236, 30, 32
    rows = [(t, wrap("OF4", d, 21, right - col)) for t, d in WHAT]
    heights = [pad * 2 + max(len(lines), 1) * lh - (lh - 26) for _, lines in rows]
    s = Svg(1280, sum(heights) + 2, alt)
    s.add(f'<rect x="1" y="1" width="1278" height="{s.h - 2}" rx="20" fill="{BG}" stroke="{STROKE}"/>')
    y = 1
    for i, ((title, lines), h) in enumerate(zip(rows, heights)):
        if i:
            s.add(f'<rect x="{left}" y="{y}" width="{right - left}" height="1" fill="{STROKE}"/>')
        s.text("SG7", left, y + pad + 24, 26, title, TXT, ls=-0.5)
        for k, line in enumerate(lines):
            s.text("OF4", col, y + pad + 22 + k * lh, 21, line, TXT2)
        y += h
    s.save("what-i-do.svg")


# ---------------------------------------------------------------- tech stack: one panel, a row per group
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
    size, gap, left, col, right, pad = 60, 14, 44, 320, 1236, 32
    per_row = (right - col + gap) // (size + gap)
    groups = []
    for title, ids, extra in STACK:
        ids = ids.split(",")
        n_rows = -(-len(ids) // per_row)
        groups.append((title, ids, extra, pad + n_rows * (size + gap) - gap + 20 + 22 + pad))
    alt = "Tech stack. " + " ".join(f"{t}: {', '.join(ICON_NAMES[i] for i in ids)}, {', '.join(c)}." for t, ids, c, _ in groups)
    s = Svg(1280, sum(g[3] for g in groups) + 2, alt)
    s.add(f'<rect x="1" y="1" width="1278" height="{s.h - 2}" rx="20" fill="{BG}" stroke="{STROKE}"/>')
    y = 1
    for i, (title, ids, extra, h) in enumerate(groups):
        if i:
            s.add(f'<rect x="{left}" y="{y}" width="{right - left}" height="1" fill="{STROKE}"/>')
        s.text("SG7", left, y + pad + 26, 26, title, TXT, ls=-0.5)
        s.text("OF4", left, y + pad + 56, 17, f"{len(ids) + len(extra)} tools", MUTED)
        for k, name in enumerate(ids):
            ix = col + (k % per_row) * (size + gap)
            iy = y + pad + (k // per_row) * (size + gap)
            s.add(f'<image x="{ix}" y="{iy}" width="{size}" height="{size}" href="data:image/svg+xml;base64,{icon(name)}"><title>{ICON_NAMES[name]}</title></image>')
        s.text("OF4", col, y + h - pad - 2, 18, "Also " + "  ·  ".join(extra), TXT2)
        y += h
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
    s.add(f'<rect x="1" y="1" width="1278" height="{s.h - 2}" rx="20" fill="{BG}" stroke="{STROKE}"/>')
    lx = 330
    s.add(f'<rect x="{lx - 1}" y="{top + 10}" width="2" height="{row * (len(JOBS) - 1)}" fill="{STROKE}"/>')
    for i, (a, b, role, where) in enumerate(JOBS):
        y = top + 16 + i * row
        current = b == "now"
        s.text("GM", lx - 34, y + 5, 17, f"{a} – {b}", BLUE_LIGHT if current else MUTED, anchor="end")
        if current:
            s.add(f'<circle cx="{lx}" cy="{y - 1}" r="7" fill="{BLUE_LIGHT}"/>')
        else:
            s.add(f'<circle cx="{lx}" cy="{y - 1}" r="6" fill="{BG}" stroke="{BLUE}" stroke-width="2.5"/>')
        s.text("SG7", lx + 36, y + 8, 29, role, TXT, ls=-0.5)
        s.text("OF4", lx + 36, y + 40, 20, where, TXT2)
        if current:
            px = lx + 36 + text_width("SG7", role, 29, -0.5) + 16
            s.add(f'<rect x="{px:.1f}" y="{y - 14}" width="58" height="26" rx="13" fill="none" stroke="{BLUE}"/>')
            s.text("OF6", px + 29, y + 4, 14, "now", BLUE_LIGHT, anchor="middle")
    s.save("experience.svg")


# ---------------------------------------------------------------- closing card (the buttons under it in the README are the links)
def cta():
    s = Svg(1280, 236, f"Let's build something. Open to product engineering, technical leadership and freelance work. Email theehteshamali@gmail.com, phone or WhatsApp {PHONE}")
    s.add(f'<rect x="1" y="1" width="1278" height="234" rx="20" fill="{BG}" stroke="{STROKE}"/>')
    s.text("SG7", 58, 112, 60, "Let’s build something.", TXT, ls=-2)
    s.text("OF4", 60, 156, 22, "Open to product engineering, technical leadership and freelance work.", TXT2)
    s.text("OF4", 60, 196, 20, f"theehteshamali@gmail.com   ·   {PHONE}, phone and WhatsApp", BLUE_LIGHT)
    s.save("cta.svg")


if __name__ == "__main__":
    for args in [("h-01.svg", "What I do", "Products, platforms and the servers they run on"),
                 ("h-02.svg", "Tech stack", "What I ship with"),
                 ("h-03.svg", "Products I’ve built", "20+ products, most in private repositories"),
                 ("h-04.svg", "Websites", "50+ live sites"),
                 ("h-05.svg", "Experience", "9+ years"),
                 ("h-06.svg", "GitHub activity", "Updated every day")]:
        heading(*args)
    w = int(max(text_width("OF4", t, 16) for t in ("theehteshamali@gmail.com", PHONE)) + 72 + 64)
    button("btn-email.svg", "Email", "theehteshamali@gmail.com", "", BLUE_DEEP, "Email theehteshamali@gmail.com", w, "mail")
    button("btn-phone.svg", "Phone", PHONE, "", "#5d78a1", f"Call {PHONE}", w, "phone")
    button("btn-whatsapp.svg", "WhatsApp", PHONE, "", "#25D366", f"WhatsApp {PHONE}", w, "chat")
    button("btn-linkedin.svg", "LinkedIn", "ehteshamaliii", "in", "#0A66C2", "LinkedIn: ehteshamaliii")
    button("btn-behance.svg", "Behance", "Design portfolio", "Be", "#1769FF", "Behance: design portfolio")
    button("btn-upwork.svg", "Upwork", "5.0 rating", "Up", "#14A800", "Upwork: 5.0 rating")
    place_chip()
    what_i_do()
    stack()
    experience()
    cta()