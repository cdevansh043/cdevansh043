"""Generates the fully F1 Racecar Pit Wall SVG suite.

Pure SVG + SMIL/CSS animations (zero JS) for native GitHub README rendering.
Standard library only.
"""
from __future__ import annotations

import html
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ASSETS_DIR = Path("assets")

BG_VOID = "#07090e"
BG_PANEL = "#0e131b"
BG_CARD = "#141b27"
BORDER = "#222c3c"
BORDER_BRIGHT = "#34435c"
TEXT = "#f4f7fb"
TEXT_DIM = "#8f9eb5"
TEXT_MUTED = "#5c6b82"

RED = "#e10600"        # F1 Racing Red / Soft Tyre
RED_BRIGHT = "#ff3b2f"
CYAN = "#00e5ff"       # DRS Telemetry
PURPLE = "#a855f7"     # Fastest Sector
GREEN = "#00e676"      # Inter / Active
YELLOW = "#ffd600"     # Medium Tyre
WHITE_HARD = "#e2e8f0" # Hard Tyre
PAPAYA = "#ff8000"
RACING_BLUE = "#3671c6"

LANG_COLORS = {
    "C": "#9fb4cc",
    "C++": "#ff2d75",
    "Python": "#00e5ff",
    "JavaScript": "#ffd600",
    "TypeScript": "#3b82f6",
    "CSS": "#a855f7",
    "HTML": "#ff6b35",
    "CMake": "#00e676",
    "Other": "#64748b",
}

TEAM_COLORS = {
    "mercedes": "#00d2be",
    "ferrari": "#dc0000",
    "red bull": "#3671c6",
    "mclaren": "#ff8000",
    "aston martin": "#229971",
    "alpine": "#0093cc",
    "williams": "#64c4ff",
    "haas": "#b6babd",
    "racing bulls": "#6692ff",
    "sauber": "#52e252",
    "audi": "#e10600",
}

FONT_SANS = "'Segoe UI', 'DejaVu Sans', Arial, sans-serif"
FONT_MONO = "'DejaVu Sans Mono', Consolas, Menlo, monospace"

STARTING_GRID = [
    {
        "pos": "P1",
        "tyre": "SOFT",
        "tyre_col": RED,
        "name": "CHRONOS",
        "cat": "F1 DATA · STREAMING · ML",
        "status": "NEXT",
        "livery": RED,
        "summary": "Live race replay & pit-strategy sim",
        "detail": "Kafka → C++ → TSDB · Monte Carlo engine",
        "stack": "Python · C++ · Kafka · WebSockets",
    },
    {
        "pos": "P2",
        "tyre": "MEDIUM",
        "tyre_col": YELLOW,
        "name": "MNEMOSYNE",
        "cat": "SYSTEMS · STORAGE · C++",
        "status": "IN DESIGN",
        "livery": YELLOW,
        "summary": "Crash-safe KV database from scratch",
        "detail": "TCP wire protocol · WAL · LSM · Raft",
        "stack": "Modern C++ · CMake · Sockets · fsync",
    },
    {
        "pos": "P3",
        "tyre": "FASTEST",
        "tyre_col": PURPLE,
        "name": "PYTHIA",
        "cat": "AI / ML · PERFORMANCE",
        "status": "IN DESIGN",
        "livery": PURPLE,
        "summary": "Zero-framework C++ inference engine",
        "detail": "Tensors · cache-blocked SIMD · INT8",
        "stack": "C++ · SIMD · Linear Alg · pybind11",
    },
]


def esc(v: Any) -> str:
    return html.escape(str(v), quote=True)


def trunc(v: str, n: int) -> str:
    s = str(v)
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def team_color(name: str) -> str:
    low = (name or "").lower()
    for k, col in TEAM_COLORS.items():
        if k in low:
            return col
    return RED


REDUCED_MOTION_CSS = "@media (prefers-reduced-motion: reduce){*{animation:none!important}}"


def svg_root(prefix: str, w: int, h: int, title: str, desc: str, body: str, extra_css: str = "") -> str:
    """Wrap `body` in an accessible <svg> root.

    Emits role="img", <title id>, <desc id>, aria-labelledby, and a <style> that
    holds `extra_css` (keyframes and classes) plus the prefers-reduced-motion rule.
    `title` and `desc` are plain text and are escaped here.
    """
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
        f'role="img" aria-labelledby="{prefix}-t {prefix}-d">\n'
        f'  <title id="{prefix}-t">{esc(title)}</title>\n'
        f'  <desc id="{prefix}-d">{esc(desc)}</desc>\n'
        f'  <style>{extra_css}{REDUCED_MOTION_CSS}</style>\n'
        f'{body}\n</svg>\n'
    )


def blink_css(p: str) -> str:
    """Opacity blink. Set `--lo` (minimum opacity) and `animation-duration` inline."""
    return (
        f".{p}-blink{{animation:{p}-blink 1s ease-in-out infinite}}"
        f"@keyframes {p}-blink{{50%{{opacity:var(--lo,.15)}}}}"
    )


def shared_defs(p: str) -> str:
    return f"""
  <defs>
    <pattern id="{p}-carbon" width="8" height="8" patternUnits="userSpaceOnUse">
      <rect width="8" height="8" fill="{BG_VOID}"/>
      <rect width="4" height="4" fill="#0d121a"/>
      <rect x="4" y="4" width="4" height="4" fill="#0d121a"/>
      <rect x="4" width="4" height="4" fill="#090d14"/>
      <rect y="4" width="4" height="4" fill="#090d14"/>
    </pattern>
    <linearGradient id="{p}-stripe" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{RED}" stop-opacity="0"/>
      <stop offset="20%" stop-color="{RED}"/>
      <stop offset="55%" stop-color="{RED_BRIGHT}"/>
      <stop offset="85%" stop-color="{YELLOW}"/>
      <stop offset="100%" stop-color="{CYAN}" stop-opacity="0"/>
    </linearGradient>
    <filter id="{p}-glow-red" x="-45%" y="-45%" width="190%" height="190%">
      <feGaussianBlur stdDeviation="3.8" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <filter id="{p}-glow-cyan" x="-45%" y="-45%" width="190%" height="190%">
      <feGaussianBlur stdDeviation="2.8" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
  </defs>"""


def kerb_strip(y: int, w: int = 1200, h: int = 7, seg: int = 24) -> str:
    return "".join(
        f'<rect x="{x}" y="{y}" width="{seg}" height="{h}" fill="{RED if (x // seg) % 2 == 0 else "#f1f5f9"}" opacity="0.82"/>'
        for x in range(0, w, seg)
    )


def topdown_car(body_col: str, accent_col: str, helmet_col: str, glow_id: str, dur: str, begin: str) -> str:
    """Top-down car. Driven along the track by the `hdr-car` CSS class (offset-path)."""
    return (
        f'<g class="hdr-car" style="animation-duration:{dur};animation-delay:{begin}">'
        f'<line x1="-56" y1="0" x2="-24" y2="0" stroke="{accent_col}" stroke-width="2" opacity="0.65"/>'
        f'<line x1="-44" y1="-6.5" x2="-22" y2="-6.5" stroke="{body_col}" stroke-width="1.3" opacity="0.48"/>'
        f'<line x1="-44" y1="6.5" x2="-22" y2="6.5" stroke="{body_col}" stroke-width="1.3" opacity="0.48"/>'
        f'<rect x="-21" y="-13.5" width="11" height="6" rx="2" fill="#090c10" stroke="#aebed1" stroke-width="0.9"/>'
        f'<rect x="-21" y="7.5" width="11" height="6" rx="2" fill="#090c10" stroke="#aebed1" stroke-width="0.9"/>'
        f'<rect x="9" y="-12" width="9" height="5" rx="1.8" fill="#090c10" stroke="#aebed1" stroke-width="0.9"/>'
        f'<rect x="9" y="7" width="9" height="5" rx="1.8" fill="#090c10" stroke="#aebed1" stroke-width="0.9"/>'
        f'<rect x="-26" y="-11" width="5" height="22" rx="1" fill="#141923" stroke="{body_col}" stroke-width="1.1"/>'
        f'<path d="M -22 -6.5 L -6 -8.5 L 6 -4.5 L 22 -2.2 L 22 2.2 L 6 4.5 L -6 8.5 L -22 6.5 Z" fill="{body_col}"/>'
        f'<path d="M -18 -1.8 L 18 -0.8 L 18 0.8 L -18 1.8 Z" fill="{accent_col}" opacity="0.9"/>'
        f'<ellipse cx="-2" cy="0" rx="5.5" ry="3" fill="#090c12"/>'
        f'<circle cx="-1" cy="0" r="2.2" fill="{helmet_col}"/>'
        f'<path d="M 19 -11 L 24 -9.2 L 24 9.2 L 19 11 L 21 0 Z" fill="{body_col}" stroke="#fff" stroke-width="0.6"/>'
        f'<circle class="hdr-blink" style="--lo:.15;animation-duration:.34s" cx="-26.5" cy="0" r="2.2" fill="{RED_BRIGHT}" filter="url(#{glow_id})"/>'
        f'</g>'
    )


def mini_side_f1(col: str, scale: float = 1.0) -> str:
    """Crisp miniature side-profile Formula 1 racecar silhouette."""
    return (
        f'<g transform="scale({scale})">'
        # Rear wing + endplate
        f'<path d="M 4 10 L 14 10 L 18 22 L 11 22 Z" fill="{col}"/>'
        f'<rect x="2" y="8" width="14" height="3" rx="1" fill="#f1f5f9"/>'
        # Main monocoque / engine cover / nose
        f'<path d="M 12 22 L 28 14 L 46 14 L 56 19 L 86 24 L 94 28 L 12 28 Z" fill="{col}"/>'
        # Airbox & shark fin highlight
        f'<path d="M 28 14 L 46 14 L 44 19 L 22 22 Z" fill="#0d1118" opacity="0.35"/>'
        # Halo & driver helmet
        f'<path d="M 47 18 Q 53 12 60 18" fill="none" stroke="#f1f5f9" stroke-width="1.8"/>'
        f'<circle cx="52" cy="17" r="2.6" fill="{YELLOW}"/>'
        # Front wing
        f'<path d="M 88 26 L 100 26 L 102 30 L 86 30 Z" fill="#f1f5f9"/>'
        # Rear slick wheel
        f'<circle cx="22" cy="27" r="9.5" fill="#0b0e14" stroke="#cbd5e1" stroke-width="1.5"/>'
        f'<circle cx="22" cy="27" r="6" fill="none" stroke="{col}" stroke-width="1.6"/>'
        f'<circle cx="22" cy="27" r="2.5" fill="#cbd5e1"/>'
        # Front slick wheel
        f'<circle cx="78" cy="27.5" r="8.5" fill="#0b0e14" stroke="#cbd5e1" stroke-width="1.5"/>'
        f'<circle cx="78" cy="27.5" r="5.2" fill="none" stroke="{col}" stroke-width="1.5"/>'
        f'<circle cx="78" cy="27.5" r="2.2" fill="#cbd5e1"/>'
        f'</g>'
    )


def build_header(data: dict[str, Any]) -> str:
    profile = data.get("profile", {})
    name = (profile.get("name") or "DEVANSH CHAUHAN").upper()
    repo_count = len([r for r in data.get("repos", []) if not r.get("archived")])
    total_contrib = int(data.get("contributions", {}).get("total", 0))
    updated = data.get("updated_date", "")

    track_path = (
        "M 45 288 L 210 288 C 280 288 300 242 380 242 "
        "C 460 242 485 296 575 296 C 665 296 690 236 790 238 "
        "C 890 240 915 292 1005 288 L 1155 288"
    )
    s1 = "M 45 288 L 210 288 C 280 288 300 242 380 242"
    s2 = "M 380 242 C 460 242 485 296 575 296 C 665 296 690 236 790 238"
    s3 = "M 790 238 C 890 240 915 292 1005 288 L 1155 288"

    lights = []
    light_css: list[str] = []
    for i in range(5):
        cx = 928 + i * 44
        ton = round(0.10 + i * 0.10, 2)
        lights.append(
            f'<rect x="{cx - 16}" y="48" width="32" height="56" rx="7" fill="#070a10" stroke="#2d394c" stroke-width="1.4"/>'
            f'<circle cx="{cx}" cy="63" r="7" fill="#18202e"/>'
            f'<circle class="hdr-lf{i}" cx="{cx}" cy="87" r="9.5" fill="#2c1215"/>'
            f'<circle class="hdr-lg{i}" cx="{cx}" cy="87" r="12" fill="{RED}" opacity="0" filter="url(#hdr-glow-red)"/>'
        )
        light_css.append(
            f".hdr-lf{i}{{animation:hdr-lf{i} 5.2s step-end infinite}}"
            f"@keyframes hdr-lf{i}{{0%{{fill:#2c1215}}{ton * 100:g}%{{fill:{RED}}}78%{{fill:#2c1215}}100%{{fill:#2c1215}}}}"
            f".hdr-lg{i}{{animation:hdr-lg{i} 5.2s step-end infinite}}"
            f"@keyframes hdr-lg{i}{{0%{{opacity:0}}{ton * 100:g}%{{opacity:.82}}78%{{opacity:0}}100%{{opacity:0}}}}"
        )

    radios = [
        "&gt; BOX BOX: EXCAVATING LEGACY C WITH EXHUME [TREE-SITTER]",
        "&gt; TELEMETRY: F1 PIT STOP PREDICTOR · PR-AUC 0.086 VS 0.042 BASELINE",
        "&gt; STARTING GRID: CHRONOS · MNEMOSYNE · PYTHIA",
        "&gt; OBJECTIVE: SUMMER 2028 SWE / RESEARCH · EUROPE",
    ]
    radio_svg = []
    for idx, line in enumerate(radios):
        radio_svg.append(
            f'<text class="hdr-radio" style="animation-delay:{idx * 14 / len(radios):g}s" x="72" y="189" '
            f'font-family="{FONT_MONO}" font-size="13.8" font-weight="700" '
            f'fill="{CYAN}" letter-spacing="0.4" opacity="{"1" if idx == 0 else "0"}">{line}</text>'
        )

    css = (
        blink_css("hdr")
        + "".join(light_css)
        + "@keyframes hdr-radio{0%,24.99%{opacity:1}25%,100%{opacity:0}}"
        + ".hdr-radio{animation:hdr-radio 14s step-end infinite}"
        + "@keyframes hdr-sheen{from{transform:translateX(0)}to{transform:translateX(780px)}}"
        + ".hdr-sheen{animation:hdr-sheen 4.4s linear infinite}"
        + "@keyframes hdr-dash{to{stroke-dashoffset:-48}}"
        + ".hdr-dash{animation:hdr-dash .65s linear infinite}"
        + f".hdr-car{{offset-path:path('{track_path}');offset-rotate:auto;animation:hdr-drive 4.3s linear infinite}}"
        + "@keyframes hdr-drive{from{offset-distance:0%}to{offset-distance:100%}}"
        + "@supports not (offset-path:path('M 0 0')){.hdr-car{transform:translate(45px,288px)}}"
    )
    title = f"{name} — Grand Prix pit wall banner"
    desc = (
        f"Profile banner styled as an F1 pit wall for {name}, car number 43. "
        f"It shows {repo_count} repositories and {total_contrib} commits in the last year, "
        "a team radio line, five starting lights, and three cars racing around a circuit."
    )
    body = f"""  {shared_defs("hdr")}
  <defs>
    <clipPath id="hdr-clip"><rect width="1200" height="348" rx="18"/></clipPath>
    <linearGradient id="hdr-sheen" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#fff" stop-opacity="0"/>
      <stop offset="50%" stop-color="#fff" stop-opacity="0.28"/>
      <stop offset="100%" stop-color="#fff" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="hdr-nameclip"><text x="142" y="108" font-family="{FONT_SANS}" font-size="56" font-weight="900" font-style="italic" letter-spacing="2.2">{esc(name)}</text></clipPath>
    <radialGradient id="hdr-r1" cx="12%" cy="22%" r="46%">
      <stop offset="0%" stop-color="{RED}" stop-opacity="0.28"/>
      <stop offset="100%" stop-color="{RED}" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="hdr-r2" cx="88%" cy="76%" r="45%">
      <stop offset="0%" stop-color="{CYAN}" stop-opacity="0.16"/>
      <stop offset="100%" stop-color="{CYAN}" stop-opacity="0"/>
    </radialGradient>
  </defs>

  <g clip-path="url(#hdr-clip)">
    <rect width="1200" height="348" fill="url(#hdr-carbon)"/>
    <rect width="1200" height="348" fill="url(#hdr-r1)"/>
    <rect width="1200" height="348" fill="url(#hdr-r2)"/>

    <!-- Livery Speed Slashes -->
    <polygon points="810,0 870,0 732,348 672,348" fill="{RED}" opacity="0.10"/>
    <polygon points="882,0 902,0 764,348 744,348" fill="#ffffff" opacity="0.04"/>
    <polygon points="914,0 930,0 792,348 776,348" fill="{YELLOW}" opacity="0.06"/>

    <!-- Ghost Racecar Silhouette + #43 -->
    <text x="635" y="182" font-family="{FONT_SANS}" font-size="168" font-weight="900" font-style="italic"
          fill="#ffffff" opacity="0.035" letter-spacing="-6">43</text>

    <!-- Hairline Grid -->
    <g stroke="#1b2434" stroke-width="1" opacity="0.5">
      <line x1="0" y1="38" x2="1200" y2="38"/>
      <line x1="0" y1="216" x2="1200" y2="216"/>
      <line x1="876" y1="38" x2="876" y2="216"/>
    </g>

    <!-- Top Live Rail -->
    <rect width="1200" height="38" fill="#05070b" opacity="0.94"/>
    <rect width="8" height="38" fill="{RED}"/>
    <circle class="hdr-blink" style="--lo:.2;animation-duration:1.1s" cx="28" cy="19" r="4.5" fill="{RED}" filter="url(#hdr-glow-red)"/>
    <text x="42" y="23.5" font-family="{FONT_MONO}" font-size="11.2" font-weight="800" fill="{TEXT}" letter-spacing="2">
      GRAND PRIX // PIT WALL LIVE
    </text>
    <text x="372" y="23.5" font-family="{FONT_MONO}" font-size="10.8" fill="{TEXT_DIM}" letter-spacing="1.4">
      C++ · PYTHON · SYSTEMS · F1 ML
    </text>
    <text x="1170" y="23.5" text-anchor="end" font-family="{FONT_MONO}" font-size="10.8" fill="{GREEN}" letter-spacing="1.1">
      ● {repo_count} REPOS · {total_contrib} COMMITS/YR · {esc(updated)}
    </text>

    <!-- Car #43 Badge -->
    <g transform="translate(52, 62)">
      <polygon points="8,0 66,0 56,56 0,56" fill="{RED}"/>
      <polygon points="68,0 75,0 65,56 58,56" fill="{YELLOW}"/>
      <text x="33" y="40" text-anchor="middle" font-family="{FONT_SANS}" font-size="30" font-weight="900" font-style="italic" fill="#fff">43</text>
    </g>

    <text x="142" y="108" font-family="{FONT_SANS}" font-size="56" font-weight="900" font-style="italic" fill="{TEXT}" letter-spacing="2.2">{esc(name)}</text>
    <g clip-path="url(#hdr-nameclip)"><rect class="hdr-sheen" x="-30" y="50" width="130" height="70" fill="url(#hdr-sheen)"/></g>

    <rect x="144" y="121" width="4" height="16" fill="{RED}"/>
    <text x="157" y="134" font-family="{FONT_MONO}" font-size="13" font-weight="700" fill="{TEXT_DIM}" letter-spacing="1.7">
      CSE (AI/ML) student · systems &amp; ML
    </text>

    <!-- Team Radio Bar -->
    <rect x="52" y="162" width="796" height="39" rx="6" fill="#080c13" stroke="{BORDER_BRIGHT}"/>
    <rect x="52" y="162" width="4" height="39" rx="2" fill="{CYAN}"/>
    <text x="832" y="185" text-anchor="end" font-family="{FONT_MONO}" font-size="9.5" font-weight="700" fill="{TEXT_MUTED}" letter-spacing="1.5">TEAM RADIO</text>
    {"".join(radio_svg)}

    <!-- 5 Red Starting Lights -->
    <rect x="900" y="44" width="248" height="10" rx="3" fill="#161f2d" stroke="#2d394c"/>
    {"".join(lights)}
    <text x="1024" y="126" text-anchor="middle" font-family="{FONT_MONO}" font-size="11" font-weight="800" fill="{TEXT_DIM}" letter-spacing="2.4">
      LIGHTS OUT <tspan fill="{RED}">■</tspan>
    </text>

    <!-- Side-Profile F1 Car Showcase Below Lights -->
    <g transform="translate(920, 140)">
      <rect x="-18" y="-4" width="248" height="62" rx="8" fill="#090d14" stroke="{BORDER}"/>
      <g transform="translate(14, 7)">{mini_side_f1(RED, 1.32)}</g>
      <text x="218" y="20" text-anchor="end" font-family="{FONT_MONO}" font-size="9.5" font-weight="800" fill="{YELLOW}" letter-spacing="1">DRS</text>
      <text x="218" y="34" text-anchor="end" font-family="{FONT_MONO}" font-size="9" font-weight="700" fill="{GREEN}">ACTIVE</text>
      <text x="218" y="48" text-anchor="end" font-family="{FONT_MONO}" font-size="8.5" fill="{TEXT_MUTED}">#43</text>
    </g>

    <!-- Sector Tags -->
    <text x="150" y="234" font-family="{FONT_MONO}" font-size="9.5" font-weight="800" fill="{RED}" letter-spacing="1.5">S1 · CHRONOS (F1 DATA)</text>
    <text x="515" y="234" font-family="{FONT_MONO}" font-size="9.5" font-weight="800" fill="{CYAN}" letter-spacing="1.5">S2 · MNEMOSYNE (SYSTEMS)</text>
    <text x="895" y="234" font-family="{FONT_MONO}" font-size="9.5" font-weight="800" fill="{PURPLE}" letter-spacing="1.5">S3 · PYTHIA (AI / ML)</text>

    <!-- Grand Prix Circuit -->
    <path d="{track_path}" fill="none" stroke="#18202c" stroke-width="30" stroke-linecap="round"/>
    <path d="{track_path}" fill="none" stroke="#283447" stroke-width="25" stroke-linecap="round"/>
    <path d="{track_path}" fill="none" stroke="#10151d" stroke-width="20" stroke-linecap="round"/>
    <path d="{s1}" fill="none" stroke="{RED}" stroke-width="2.6" opacity="0.82" stroke-linecap="round"/>
    <path d="{s2}" fill="none" stroke="{CYAN}" stroke-width="2.6" opacity="0.82" stroke-linecap="round"/>
    <path d="{s3}" fill="none" stroke="{PURPLE}" stroke-width="2.6" opacity="0.82" stroke-linecap="round"/>
    <path d="{track_path}" fill="none" stroke="#e8eff8" stroke-width="1.6" stroke-dasharray="10 14" opacity="0.48" class="hdr-dash"/>

    <!-- Checkered Start/Finish Line -->
    <g transform="translate(88, 276)">
      <rect x="0" y="0" width="4" height="6" fill="#fff"/><rect x="4" y="0" width="4" height="6" fill="#090c10"/>
      <rect x="0" y="6" width="4" height="6" fill="#090c10"/><rect x="4" y="6" width="4" height="6" fill="#fff"/>
      <rect x="0" y="12" width="4" height="6" fill="#fff"/><rect x="4" y="12" width="4" height="6" fill="#090c10"/>
      <rect x="0" y="18" width="4" height="6" fill="#090c10"/><rect x="4" y="18" width="4" height="6" fill="#fff"/>
    </g>

    <!-- 3-Car Battle on Track! -->
    {topdown_car(RED, "#ffffff", YELLOW, "hdr-glow-red", "4.3s", "0s")}
    {topdown_car(RACING_BLUE, YELLOW, "#ffffff", "hdr-glow-cyan", "4.3s", "-1.1s")}
    {topdown_car(PAPAYA, "#111", CYAN, "hdr-glow-cyan", "4.3s", "-2.4s")}

    <!-- FIA Red/White Rumble Kerb Bottom Edge -->
    {kerb_strip(341, 1200, 7, 24)}
  </g>
  <rect x="0.75" y="0.75" width="1198.5" height="346.5" rx="17.5" fill="none" stroke="{BORDER_BRIGHT}" stroke-width="1.5"/>"""
    return svg_root("hdr", 1200, 348, title, desc, body, css)


def build_section_bar(p: str, idx: str, title: str, subtitle: str, accent: str) -> str:
    body = f"""  <defs>
    <linearGradient id="{p}-g" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{accent}"/>
      <stop offset="40%" stop-color="{accent}" stop-opacity="0.45"/>
      <stop offset="100%" stop-color="{BORDER}" stop-opacity="0.1"/>
    </linearGradient>
  </defs>
  <rect width="1200" height="52" rx="10" fill="{BG_PANEL}" stroke="{BORDER}"/>
  <polygon points="0,10 10,0 64,0 50,52 0,52" fill="{accent}"/>
  <text x="27" y="32" text-anchor="middle" font-family="{FONT_MONO}" font-size="15.5" font-weight="800" fill="#07090e">{esc(idx)}</text>
  <text x="74" y="33" font-family="{FONT_SANS}" font-size="21" font-weight="900" font-style="italic" fill="{TEXT}" letter-spacing="1.8">{esc(title)}</text>
  <text x="1174" y="31" text-anchor="end" font-family="{FONT_MONO}" font-size="11" font-weight="700" fill="{TEXT_DIM}" letter-spacing="1.5">{esc(subtitle)}</text>
  <rect x="62" y="49" width="1122" height="3" fill="url(#{p}-g)"/>"""
    return svg_root(p, 1200, 52, f"Section {idx}: {title}", f"Section divider {idx}, {title}. {subtitle}.", body)


def build_telemetry(data: dict[str, Any]) -> str:
    languages = data.get("languages", {})
    contrib = data.get("contributions", {})
    repos = data.get("repos", [])

    total_bytes = sum(languages.values()) or 1
    sl = sorted(languages.items(), key=lambda kv: kv[1], reverse=True)
    top = sl[:5]
    if len(sl) > 5:
        other = sum(v for _, v in sl[5:])
        if other > 0:
            top.append(("Other", other))

    bx, by, bw, bh = 34, 88, 338, 15
    segs, cx = [], bx
    for lang, b in top:
        w = max(4.0, bw * b / total_bytes)
        if cx + w > bx + bw:
            w = bx + bw - cx
        segs.append(f'<rect x="{cx:.1f}" y="{by}" width="{w:.1f}" height="{bh}" fill="{LANG_COLORS.get(lang, LANG_COLORS["Other"])}"/>')
        cx += w

    rows = []
    for i, (lang, b) in enumerate(top[:6]):
        y = 132 + i * 28
        pct = 100.0 * b / total_bytes
        kb = b / 1024.0
        col = LANG_COLORS.get(lang, LANG_COLORS["Other"])
        fw = max(4.0, 108.0 * pct / 100.0)
        rows.append(
            f'<circle cx="42" cy="{y - 4}" r="5" fill="{col}"/>'
            f'<text x="56" y="{y}" font-family="{FONT_MONO}" font-size="12.5" font-weight="700" fill="{TEXT}">{esc(lang)}</text>'
            f'<rect x="150" y="{y - 9.5}" width="108" height="9" rx="4" fill="#182230"/>'
            f'<rect class="tel-bar" x="150" y="{y - 9.5}" width="{fw:.1f}" height="9" rx="4" fill="{col}"/>'
            f'<text x="372" y="{y}" text-anchor="end" font-family="{FONT_MONO}" font-size="11.5" fill="{TEXT_DIM}">{pct:4.1f}% · {kb:3.0f}K</text>'
        )

    weekly = contrib.get("weekly", []) or [{"week": "", "count": 0}] * 52
    counts = [int(w.get("count", 0)) for w in weekly]
    max_c = max(counts) if max(counts) > 0 else 1
    gx, gy, gw, gh = 432, 166, 468, 104
    pts = [(gx + gw * i / max(1, len(counts) - 1), gy + gh - gh * (c / max_c) * 0.78) for i, c in enumerate(counts)]
    line_d = "M " + " L ".join(f"{px:.1f} {py:.1f}" for px, py in pts)
    area_d = line_d + f" L {gx + gw:.1f} {gy + gh:.1f} L {gx:.1f} {gy + gh:.1f} Z"
    grid = "".join(f'<line x1="{gx}" y1="{gy + gh * g / 3:.1f}" x2="{gx + gw}" y2="{gy + gh * g / 3:.1f}" stroke="#1c2635" stroke-dasharray="3 5"/>' for g in range(4))
    pidx = counts.index(max(counts))
    px, py = pts[pidx]
    pval = counts[pidx]

    repo_count = len([r for r in repos if not r.get("archived")])
    active_days = int(contrib.get("active_days", 0))
    total_contrib = int(contrib.get("total", 0))

    def tyre_gauge(cx: int, cy: int, r: int, compound_col: str, val: str, lbl: str, sub: str) -> str:
        """Pirelli-inspired F1 slick tyre compound gauge."""
        return (
            f'<circle cx="{cx}" cy="{cy}" r="{r + 4}" fill="#080b10" stroke="#2c3545" stroke-width="2"/>'
            f'<circle class="tel-spin" cx="{cx}" cy="{cy}" r="{r - 2}" fill="none" stroke="{compound_col}" stroke-width="4.5" stroke-dasharray="40 12" opacity="0.92"/>'
            f'<circle cx="{cx}" cy="{cy}" r="{r - 8}" fill="{BG_CARD}" stroke="#263042" stroke-width="1"/>'
            f'<text x="{cx}" y="{cy + 5}" text-anchor="middle" font-family="{FONT_MONO}" font-size="14" font-weight="800" fill="{TEXT}">{esc(val)}</text>'
            f'<text x="{cx}" y="{cy + 48}" text-anchor="middle" font-family="{FONT_MONO}" font-size="9.5" font-weight="800" fill="{compound_col}" letter-spacing="1.2">{esc(lbl)}</text>'
            f'<text x="{cx}" y="{cy + 61}" text-anchor="middle" font-family="{FONT_MONO}" font-size="8.8" fill="{TEXT_MUTED}">{esc(sub)}</text>'
        )

    css = (
        ".tel-bar{transform-box:fill-box;transform-origin:left center;animation:tel-grow 1.1s ease-out}"
        "@keyframes tel-grow{from{transform:scaleX(0)}to{transform:scaleX(1)}}"
        ".tel-spin{transform-box:fill-box;transform-origin:center;animation:tel-rot 14s linear infinite}"
        "@keyframes tel-rot{to{transform:rotate(360deg)}}"
        ".tel-scan{animation:tel-sweep 8.5s linear infinite}"
        f"@keyframes tel-sweep{{0%,100%{{transform:translateX(0)}}50%{{transform:translateX({gw}px)}}}}"
    )
    title = "Live F1 telemetry dashboard"
    desc = (
        f"GitHub activity styled as race telemetry: language mix, weekly commit trace over 52 weeks "
        f"(one-year total {total_contrib}, active days {active_days}, best streak {int(contrib.get('longest_streak', 0))} days, "
        f"peak day {int(contrib.get('peak_day_count', 0))} commits), and gauges for {repo_count} repositories, "
        f"{active_days} active days and {total_contrib} commits."
    )
    body = f"""  {shared_defs("tel")}
  <defs>
    <clipPath id="tel-bc"><rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="7.5"/></clipPath>
    <linearGradient id="tel-area" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{CYAN}" stop-opacity="0.40"/>
      <stop offset="100%" stop-color="{CYAN}" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="tel-tr" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{RED}"/><stop offset="55%" stop-color="{CYAN}"/><stop offset="100%" stop-color="{PURPLE}"/>
    </linearGradient>
  </defs>
  <rect width="1200" height="328" rx="14" fill="url(#tel-carbon)" stroke="{BORDER_BRIGHT}" stroke-width="1.2"/>

  <!-- Power Unit -->
  <rect x="18" y="18" width="374" height="292" rx="12" fill="{BG_PANEL}" stroke="{BORDER}"/>
  <rect x="18" y="18" width="374" height="4" rx="2" fill="{RED}"/>
  <text x="34" y="48" font-family="{FONT_MONO}" font-size="11.2" font-weight="800" fill="{RED}" letter-spacing="1.8">POWER UNIT MIX</text>
  <text x="372" y="48" text-anchor="end" font-family="{FONT_MONO}" font-size="10.2" fill="{TEXT_MUTED}">{total_bytes/1024:.0f} KB TRACKED</text>
  <text x="34" y="72" font-family="{FONT_SANS}" font-size="17" font-weight="800" fill="{TEXT}">Codebase Displacement</text>
  <g clip-path="url(#tel-bc)"><rect x="{bx}" y="{by}" width="{bw}" height="{bh}" fill="#182230"/>{"".join(segs)}</g>
  {"".join(rows)}

  <!-- Lap Pace Trace -->
  <rect x="408" y="18" width="516" height="292" rx="12" fill="{BG_PANEL}" stroke="{BORDER}"/>
  <rect x="408" y="18" width="516" height="4" rx="2" fill="{CYAN}"/>
  <text x="428" y="48" font-family="{FONT_MONO}" font-size="11.2" font-weight="800" fill="{CYAN}" letter-spacing="1.8">RACE PACE TELEMETRY</text>
  <text x="904" y="48" text-anchor="end" font-family="{FONT_MONO}" font-size="10.2" fill="{GREEN}">● 52-WEEK LIVE</text>
  <g transform="translate(428, 66)">
    <rect width="110" height="58" rx="7" fill="{BG_CARD}" stroke="{BORDER}"/>
    <text x="12" y="20" font-family="{FONT_MONO}" font-size="9.2" fill="{TEXT_MUTED}">LAPS (1Y)</text>
    <text x="12" y="46" font-family="{FONT_MONO}" font-size="22" font-weight="800" fill="{TEXT}">{total_contrib}</text>
    <rect x="120" width="110" height="58" rx="7" fill="{BG_CARD}" stroke="{BORDER}"/>
    <text x="132" y="20" font-family="{FONT_MONO}" font-size="9.2" fill="{TEXT_MUTED}">ACTIVE DAYS</text>
    <text x="132" y="46" font-family="{FONT_MONO}" font-size="22" font-weight="800" fill="{CYAN}">{active_days}</text>
    <rect x="240" width="110" height="58" rx="7" fill="{BG_CARD}" stroke="{BORDER}"/>
    <text x="252" y="20" font-family="{FONT_MONO}" font-size="9.2" fill="{TEXT_MUTED}">BEST STINT</text>
    <text x="252" y="46" font-family="{FONT_MONO}" font-size="22" font-weight="800" fill="{PURPLE}">{int(contrib.get("longest_streak", 0))}d</text>
    <rect x="360" width="112" height="58" rx="7" fill="{BG_CARD}" stroke="{BORDER}"/>
    <text x="372" y="20" font-family="{FONT_MONO}" font-size="9.2" fill="{TEXT_MUTED}">PEAK / DAY</text>
    <text x="372" y="46" font-family="{FONT_MONO}" font-size="22" font-weight="800" fill="{GREEN}">{int(contrib.get("peak_day_count", 0))}</text>
  </g>
  <text x="432" y="148" font-family="{FONT_MONO}" font-size="10.2" fill="{TEXT_DIM}" letter-spacing="1">WEEKLY THROTTLE TRACE (COMMITS / WEEK)</text>
  {grid}
  <path d="{area_d}" fill="url(#tel-area)"/>
  <path d="{line_d}" fill="none" stroke="url(#tel-tr)" stroke-width="2.6" stroke-linejoin="round" stroke-linecap="round"/>
  <circle cx="{px:.1f}" cy="{py:.1f}" r="5" fill="{PURPLE}" stroke="#fff" stroke-width="1.5"/>
  <rect x="{min(max(gx, px - 28), gx + gw - 58):.1f}" y="{max(gy - 10, py - 28):.1f}" width="56" height="17" rx="4" fill="#130d24" stroke="{PURPLE}"/>
  <text x="{min(max(gx + 28, px), gx + gw - 30):.1f}" y="{max(gy + 2, py - 16):.1f}" text-anchor="middle" font-family="{FONT_MONO}" font-size="9.5" font-weight="800" fill="{PURPLE}">PB {pval}</text>
  <g class="tel-scan"><line x1="{gx}" y1="{gy}" x2="{gx}" y2="{gy + gh}" stroke="{CYAN}" stroke-width="1.5" opacity="0.55"/></g>
  <text x="{gx}" y="{gy + gh + 20}" font-family="{FONT_MONO}" font-size="9.5" fill="{TEXT_MUTED}">52W AGO</text>
  <text x="{gx + gw/2:.0f}" y="{gy + gh + 20}" text-anchor="middle" font-family="{FONT_MONO}" font-size="9.5" fill="{TEXT_MUTED}">MID-SEASON</text>
  <text x="{gx + gw}" y="{gy + gh + 20}" text-anchor="end" font-family="{FONT_MONO}" font-size="9.5" fill="{TEXT_MUTED}">NOW</text>

  <!-- Pirelli Tyre Compound Stats -->
  <rect x="940" y="18" width="242" height="292" rx="12" fill="{BG_PANEL}" stroke="{BORDER}"/>
  <rect x="940" y="18" width="242" height="4" rx="2" fill="{YELLOW}"/>
  <text x="958" y="48" font-family="{FONT_MONO}" font-size="11.2" font-weight="800" fill="{YELLOW}" letter-spacing="1.6">TYRE COMPOUNDS</text>
  {tyre_gauge(985, 148, 28, RED, str(repo_count), "SOFT [S]", "REPOS")}
  {tyre_gauge(1061, 148, 28, YELLOW, str(active_days), "MED [M]", "ACTIVE D")}
  {tyre_gauge(1137, 148, 28, WHITE_HARD, str(total_contrib), "HARD [H]", "COMMITS")}
"""
    return svg_root("tel", 1200, 328, title, desc, body, css)


def build_next_grid(data: dict[str, Any]) -> str:
    """Chronos as a wide NEXT card on row one; Mnemosyne and Pythia share row two."""
    H = 366
    cards = []

    def card(i: int, item: dict[str, Any], x: int, y: int, cw: int, ch: int, wide: bool) -> str:
        col = item["livery"]
        head = (
            f'<g transform="translate({x}, {y})">'
            f'<rect width="{cw}" height="{ch}" rx="12" fill="{BG_PANEL}" stroke="{BORDER_BRIGHT}"/>'
            f'<clipPath id="sg-c{i}"><rect width="{cw}" height="{ch}" rx="12"/></clipPath>'
            f'<g clip-path="url(#sg-c{i})"><rect width="{cw}" height="4" fill="{col}"/></g>'
            f'<text x="20" y="32" font-family="{FONT_MONO}" font-size="10.2" font-weight="800" fill="{col}" letter-spacing="1.4">{esc(item["pos"])} · {esc(item["tyre"])} · {esc(item["cat"])}</text>'
        )
        if wide:
            return (
                head
                + f'<g transform="translate({cw - 250}, 36)">{mini_side_f1(col, 2.0)}</g>'
                + f'<text x="20" y="72" font-family="{FONT_SANS}" font-size="26" font-weight="900" font-style="italic" fill="{TEXT}" letter-spacing="1.0">{esc(item["name"])}</text>'
                + f'<rect x="20" y="84" width="76" height="19" rx="4" fill="{col}" fill-opacity="0.16" stroke="{col}" stroke-width="0.9"/>'
                + f'<text x="58" y="97" text-anchor="middle" font-family="{FONT_MONO}" font-size="8.8" font-weight="800" fill="{col}">{esc(item["status"])}</text>'
                + f'<text x="330" y="70" font-family="{FONT_SANS}" font-size="15" font-weight="600" fill="{TEXT}">{esc(item["summary"])}</text>'
                + f'<text x="330" y="94" font-family="{FONT_SANS}" font-size="12.5" fill="{TEXT_DIM}">{esc(item["detail"])}</text>'
                + f'<line x1="20" y1="114" x2="{cw - 20}" y2="114" stroke="{BORDER}"/>'
                + f'<text x="20" y="136" font-family="{FONT_MONO}" font-size="10.5" fill="{TEXT_MUTED}">{esc(item["stack"])}</text>'
                + '</g>'
            )
        return (
            head
            + f'<g transform="translate({cw - 140}, 40)">{mini_side_f1(col, 1.04)}</g>'
            + f'<text x="20" y="66" font-family="{FONT_SANS}" font-size="22.5" font-weight="900" font-style="italic" fill="{TEXT}" letter-spacing="1.0">{esc(item["name"])}</text>'
            + f'<rect x="20" y="78" width="76" height="19" rx="4" fill="{col}" fill-opacity="0.16" stroke="{col}" stroke-width="0.9"/>'
            + f'<text x="58" y="91" text-anchor="middle" font-family="{FONT_MONO}" font-size="8.8" font-weight="800" fill="{col}">{esc(item["status"])}</text>'
            + f'<text x="20" y="120" font-family="{FONT_SANS}" font-size="12.5" font-weight="600" fill="{TEXT}">{esc(item["summary"])}</text>'
            + f'<text x="20" y="138" font-family="{FONT_SANS}" font-size="11.5" fill="{TEXT_DIM}">{esc(item["detail"])}</text>'
            + f'<line x1="20" y1="148" x2="{cw - 20}" y2="148" stroke="{BORDER}"/>'
            + f'<text x="20" y="164" font-family="{FONT_MONO}" font-size="10" fill="{TEXT_MUTED}">{esc(item["stack"])}</text>'
            + '</g>'
        )

    full_w = 1164
    cards.append(card(0, STARTING_GRID[0], 18, 20, full_w, 150, True))
    half_w = (full_w - 21) // 2
    for j, item in enumerate(STARTING_GRID[1:3]):
        cards.append(card(j + 1, item, 18 + j * (half_w + 21), 184, half_w, 172, False))
    body = (
        f'  {shared_defs("sg")}\n'
        f'  <rect width="1200" height="{H}" rx="14" fill="url(#sg-carbon)" stroke="{BORDER_BRIGHT}" stroke-width="1.2"/>\n'
        f'  {"".join(cards)}'
    )
    return svg_root(
        "sg", 1200, H,
        "Starting Grid: Chronos, Mnemosyne, Pythia",
        "Upcoming projects. Chronos is next: a live race replay and pit-strategy simulator. "
        "Mnemosyne, a crash-safe key-value database, and Pythia, a C++ inference engine, are in design.",
        body,
    )


def build_race_control(data: dict[str, Any]) -> str:
    f1 = data.get("f1", {})
    next_race, last_race = f1.get("next_race"), f1.get("last_race")
    season = f1.get("season", datetime.now(timezone.utc).year)
    drivers = f1.get("driver_standings", [])[:3]
    constructors = f1.get("constructor_standings", [])[:3]

    if next_race:
        d = int(next_race.get("days_until", 0))
        badge, bcol = ("RACE DAY" if d == 0 else f"IN {d}D"), (RED if d <= 3 else GREEN)
        head, sub, tag = trunc(next_race.get("name", "Grand Prix"), 26), f"RD {next_race.get('round', '?')} · {trunc(next_race.get('circuit', ''), 28)} · {next_race.get('date', '')}", "NEXT GRAND PRIX"
    elif last_race:
        badge, bcol = f"RD {last_race.get('round', '')} DONE", YELLOW
        head, sub, tag = trunc(last_race.get("name", "Season Complete"), 26), f"{season} FINALE · {trunc(last_race.get('circuit', ''), 26)} · {last_race.get('date', '')}", "OFF-SEASON · LAST RESULT"
    else:
        badge, bcol, head, sub, tag = "STANDBY", YELLOW, "Awaiting FIA Calendar", "Timing feed refreshes every 6h", "RACE CONTROL"

    c1, c2, c3, cw = 34, 418, 802, 364

    podium = []
    if last_race and last_race.get("podium"):
        for idx, p in enumerate(last_race["podium"][:3]):
            y = 148 + idx * 30
            tc = team_color(p.get("team", ""))
            pc = YELLOW if idx == 0 else (TEXT if idx == 1 else "#cd7f32")
            podium.append(
                f'<rect x="{c1}" y="{y - 16}" width="{cw}" height="24" rx="4" fill="{BG_CARD}"/>'
                f'<rect x="{c1}" y="{y - 16}" width="4" height="24" rx="2" fill="{tc}"/>'
                f'<text x="{c1 + 18}" y="{y}" font-family="{FONT_MONO}" font-size="11.5" font-weight="800" fill="{pc}">P{esc(p["pos"])}</text>'
                f'<text x="{c1 + 48}" y="{y}" font-family="{FONT_MONO}" font-size="12" font-weight="800" fill="{TEXT}">{esc(p["code"])}</text>'
                f'<text x="{c1 + 92}" y="{y}" font-family="{FONT_SANS}" font-size="11.5" fill="{TEXT_DIM}">{esc(trunc(p.get("team", ""), 16))}</text>'
                f'<text x="{c1 + cw - 12}" y="{y}" text-anchor="end" font-family="{FONT_MONO}" font-size="11" fill="{TEXT}">{esc(trunc(p.get("time", ""), 13))}</text>'
            )

    wdc = []
    if drivers:
        mp = max(float(d.get("points", 1)) for d in drivers) or 1.0
        for idx, d in enumerate(drivers):
            y = 148 + idx * 30
            tc = team_color(d.get("team", ""))
            bw = max(8.0, 110.0 * float(d.get("points", 0)) / mp)
            wdc.append(
                f'<rect x="{c2}" y="{y - 16}" width="{cw}" height="24" rx="4" fill="{BG_CARD}"/>'
                f'<rect x="{c2}" y="{y - 16}" width="4" height="24" rx="2" fill="{tc}"/>'
                f'<text x="{c2 + 18}" y="{y}" font-family="{FONT_MONO}" font-size="11.5" font-weight="800" fill="{TEXT_DIM}">{esc(d["pos"])}</text>'
                f'<text x="{c2 + 40}" y="{y}" font-family="{FONT_MONO}" font-size="12" font-weight="800" fill="{TEXT}">{esc(d["code"])}</text>'
                f'<rect x="{c2 + 90}" y="{y - 9}" width="110" height="8" rx="4" fill="#090d14"/>'
                f'<rect x="{c2 + 90}" y="{y - 9}" width="{bw:.1f}" height="8" rx="4" fill="{tc}"/>'
                f'<text x="{c2 + cw - 12}" y="{y}" text-anchor="end" font-family="{FONT_MONO}" font-size="11.5" font-weight="800" fill="{TEXT}">{int(d["points"])} <tspan fill="{TEXT_MUTED}" font-size="9">PTS</tspan></text>'
            )

    wcc = []
    for idx, c in enumerate(constructors):
        y = 148 + idx * 30
        tc = team_color(c.get("name", ""))
        wcc.append(
            f'<rect x="{c3}" y="{y - 16}" width="{cw}" height="24" rx="4" fill="{BG_CARD}"/>'
            f'<rect x="{c3}" y="{y - 16}" width="4" height="24" rx="2" fill="{tc}"/>'
            f'<text x="{c3 + 18}" y="{y}" font-family="{FONT_MONO}" font-size="11.5" font-weight="800" fill="{TEXT_DIM}">P{esc(c["pos"])}</text>'
            f'<text x="{c3 + 54}" y="{y}" font-family="{FONT_MONO}" font-size="12" font-weight="800" fill="{TEXT}">{esc(trunc(c["name"].upper(), 18))}</text>'
            f'<text x="{c3 + cw - 12}" y="{y}" text-anchor="end" font-family="{FONT_MONO}" font-size="11.5" font-weight="800" fill="{tc}">{int(c["points"])} <tspan fill="{TEXT_MUTED}" font-size="9">PTS</tspan></text>'
        )

    css = blink_css("rc")
    title = "Race Control: next Grand Prix and championship standings"
    desc = (
        f"{tag}: {head}, {sub}. Status {badge}. "
        f"Last podium, top 3 drivers and top 3 constructors of the {season} Formula 1 season from Jolpica."
    )
    body = f"""  {shared_defs("rc")}
  <rect width="1200" height="250" rx="14" fill="url(#rc-carbon)" stroke="{BORDER_BRIGHT}" stroke-width="1.2"/>
  <rect x="18" y="18" width="1164" height="214" rx="12" fill="{BG_PANEL}" stroke="{BORDER}"/>
  <rect x="18" y="18" width="1164" height="4" rx="2" fill="{YELLOW}"/>
  <circle class="rc-blink" style="--lo:.2;animation-duration:1.3s" cx="38" cy="43" r="4" fill="{RED}"/>
  <text x="50" y="47" font-family="{FONT_MONO}" font-size="11.2" font-weight="800" fill="{YELLOW}" letter-spacing="1.6">{esc(tag)}</text>
  <rect x="1048" y="31" width="118" height="22" rx="5" fill="{bcol}" fill-opacity="0.16" stroke="{bcol}"/>
  <text x="1107" y="46" text-anchor="middle" font-family="{FONT_MONO}" font-size="10" font-weight="800" fill="{bcol}">{esc(badge)}</text>
  <text x="34" y="80" font-family="{FONT_SANS}" font-size="25" font-weight="900" font-style="italic" fill="{TEXT}">{esc(head)}</text>
  <text x="34" y="100" font-family="{FONT_MONO}" font-size="11" fill="{TEXT_DIM}">{esc(sub)}</text>
  <text x="{c1}" y="124" font-family="{FONT_MONO}" font-size="10" font-weight="700" fill="{TEXT_MUTED}" letter-spacing="1.2">LAST PODIUM ({esc(season)})</text>
  <text x="{c2}" y="124" font-family="{FONT_MONO}" font-size="10" font-weight="700" fill="{TEXT_MUTED}" letter-spacing="1.2">WDC TOP 3 ({esc(season)})</text>
  <text x="{c3}" y="124" font-family="{FONT_MONO}" font-size="10" font-weight="700" fill="{TEXT_MUTED}" letter-spacing="1.2">WCC TOP 3 ({esc(season)})</text>
  {"".join(podium)}{"".join(wdc)}{"".join(wcc)}"""
    return svg_root("rc", 1200, 250, title, desc, body, css)


def build_footer(data: dict[str, Any]) -> str:
    sq = "".join(
        f'<rect x="{c * 15}" y="{r * 15}" width="15" height="15" fill="#e6edf6" opacity="0.9"/>'
        for r in range(2) for c in range(80) if (r + c) % 2 == 0
    )
    css = "@keyframes ftr-sweep{from{transform:translateX(-120px)}to{transform:translateX(1300px)}}.ftr-car{animation:ftr-sweep 7s linear infinite}"
    body = f"""  {shared_defs("ftr")}
  <defs><clipPath id="ftr-c"><rect width="1200" height="132" rx="12"/></clipPath></defs>
  <g clip-path="url(#ftr-c)">
    <rect width="1200" height="132" fill="url(#ftr-carbon)"/>
    <rect width="1200" height="30" fill="#0d131d"/>{sq}
    <rect y="30" width="1200" height="3.5" fill="url(#ftr-stripe)"/>
    <text x="600" y="59" text-anchor="middle" font-family="{FONT_MONO}" font-size="13" font-weight="700" fill="{TEXT}" letter-spacing="1.4">
      ENGINEERED BY <tspan fill="{RED}">DEVANSH CHAUHAN</tspan> (#43)  ·  GRAND PRIX PIT WALL · AUTO-SYNCED
    </text>
    <text x="600" y="81" text-anchor="middle" font-family="{FONT_MONO}" font-size="10.5" fill="{TEXT_DIM}" letter-spacing="1.2">
      &quot;BOX BOX — LIGHTS OUT AND AWAY WE CODE.&quot;  ·  LAST SYNC: {esc(data.get("updated_at", ""))}
    </text>
    <line x1="0" y1="95" x2="1200" y2="95" stroke="#1e2736" stroke-dasharray="10 12"/>
    <g transform="translate(0, 98)">
      <g class="ftr-car">{mini_side_f1(RED, 0.72)}</g>
    </g>
    {kerb_strip(126, 1200, 6, 24)}
  </g>
  <rect x="0.75" y="0.75" width="1198.5" height="130.5" rx="11.5" fill="none" stroke="{BORDER_BRIGHT}" stroke-width="1.2"/>"""
    return svg_root(
        "ftr", 1200, 132,
        "Checkered flag footer",
        "Footer with a checkered flag strip and a red F1 car driving across. "
        "It credits Devansh Chauhan, car number 43, and shows the last automatic sync time.",
        body, css,
    )


def generate_all(data: dict[str, Any]) -> list[Path]:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    files = {
        "header.svg": build_header(data),
        "telemetry.svg": build_telemetry(data),
        "next_grid.svg": build_next_grid(data),
        "race_control.svg": build_race_control(data),
        "footer.svg": build_footer(data),
        "sec_garage.svg": build_section_bar("s1", "01", "THE GARAGE", "SHIPPED & ACTIVE BUILDS", RED),
        "sec_telemetry.svg": build_section_bar("s2", "02", "LIVE TELEMETRY", "POWER UNIT · LAPS · TYRES", CYAN),
        "sec_grid.svg": build_section_bar("s3", "03", "STARTING GRID", "CHRONOS · MNEMOSYNE · PYTHIA", PURPLE),
        "sec_racecontrol.svg": build_section_bar("s4", "04", "RACE CONTROL", "JOLPICA F1 · RACE RESULTS", YELLOW),
        "sec_stack.svg": build_section_bar("s5", "05", "PIT BOX STACK", "LANGUAGES · FRAMEWORKS · TOOLS", GREEN),
        "sec_track.svg": build_section_bar("s6", "06", "LAP CIRCUIT", "ANIMATED CONTRIBUTION SNAKE", RED_BRIGHT),
    }
    out = []
    for k, v in files.items():
        p = ASSETS_DIR / k
        p.write_text(v.strip() + "\n", encoding="utf-8")
        out.append(p)
    return out


if __name__ == "__main__":
    tp = Path("data/telemetry.json")
    generate_all(json.loads(tp.read_text(encoding="utf-8")) if tp.exists() else {})
    print("Generated F1 Grand Prix SVG suite")
