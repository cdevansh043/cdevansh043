"""Generates broadcast-grade animated F1 Pit Wall SVGs from live telemetry JSON.

All SVGs use pure SVG + SMIL/CSS animations (zero JS) so they render natively
inside GitHub README <img> tags on desktop and mobile.
"""
from __future__ import annotations

import html
import json
import math
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

ASSETS_DIR = Path("assets")

# F1 Pit Wall / AWS Telemetry Palette
BG_DEEP = "#080b10"
BG_PANEL = "#0d121a"
BG_ELEVATED = "#131a26"
BORDER = "#1f2937"
BORDER_BRIGHT = "#303d52"
TEXT = "#f3f6fb"
TEXT_DIM = "#8b98ac"
TEXT_MUTED = "#5a6679"

RED = "#ff1e00"       # Scuderia Racing Red
RED_SOFT = "#ff4b33"
PURPLE = "#a855f7"    # Fastest Sector
GREEN = "#00e676"     # Personal Best / Live
CYAN = "#00e5ff"      # DRS / Telemetry Stream
AMBER = "#ffb300"     # Pit Window / Caution

LANG_COLORS = {
    "C": "#8fa3bf",
    "C++": "#ff2d75",
    "Python": "#00e5ff",
    "JavaScript": "#ffd600",
    "TypeScript": "#3178c6",
    "CSS": "#a855f7",
    "HTML": "#ff6b35",
    "CMake": "#00e676",
    "Shell": "#4ade80",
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
    "rb": "#6692ff",
    "racing bulls": "#6692ff",
    "sauber": "#52e252",
    "kick sauber": "#52e252",
    "audi": "#ff1e00",
    "cadillac": "#e2e8f0",
}

FONT_SANS = "'Segoe UI', 'DejaVu Sans', Arial, sans-serif"
FONT_MONO = "'DejaVu Sans Mono', Consolas, Menlo, monospace"


def esc(val: Any) -> str:
    return html.escape(str(val), quote=True)


def trunc(val: str, max_len: int) -> str:
    s = str(val)
    return s if len(s) <= max_len else s[: max_len - 1].rstrip() + "…"


def team_color(team_name: str) -> str:
    low = (team_name or "").lower()
    for key, col in TEAM_COLORS.items():
        if key in low:
            return col
    return RED


def carbon_defs(prefix: str) -> str:
    return f"""
  <defs>
    <pattern id="{prefix}-carbon" width="8" height="8" patternUnits="userSpaceOnUse">
      <rect width="8" height="8" fill="{BG_DEEP}"/>
      <rect width="4" height="4" fill="#0d121a"/>
      <rect x="4" y="4" width="4" height="4" fill="#0d121a"/>
      <rect x="4" width="4" height="4" fill="#0a0e15"/>
      <rect y="4" width="4" height="4" fill="#0a0e15"/>
    </pattern>
    <linearGradient id="{prefix}-redline" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{RED}" stop-opacity="0"/>
      <stop offset="20%" stop-color="{RED}"/>
      <stop offset="55%" stop-color="{RED_SOFT}"/>
      <stop offset="85%" stop-color="{PURPLE}"/>
      <stop offset="100%" stop-color="{CYAN}" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="{prefix}-topglow" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{RED}" stop-opacity="0.16"/>
      <stop offset="50%" stop-color="{BG_PANEL}" stop-opacity="0"/>
      <stop offset="100%" stop-color="{CYAN}" stop-opacity="0.12"/>
    </linearGradient>
    <filter id="{prefix}-glow-red" x="-40%" y="-40%" width="180%" height="180%">
      <feGaussianBlur stdDeviation="3.5" result="blur"/>
      <feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <filter id="{prefix}-glow-cyan" x="-40%" y="-40%" width="180%" height="180%">
      <feGaussianBlur stdDeviation="2.8" result="blur"/>
      <feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <filter id="{prefix}-glow-purple" x="-40%" y="-40%" width="180%" height="180%">
      <feGaussianBlur stdDeviation="2.8" result="blur"/>
      <feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
  </defs>"""


def build_header(data: dict[str, Any]) -> str:
    profile = data.get("profile", {})
    name = (profile.get("name") or "DEVANSH CHAUHAN").upper()
    repos_count = len([r for r in data.get("repos", []) if not r.get("archived")])
    total_contrib = data.get("contributions", {}).get("total", 0)
    updated = data.get("updated_date", "")

    # Iconic sweeping GP track curve across the bottom bay
    track_path = (
        "M 45 268 L 210 268 C 280 268 300 226 380 226 "
        "C 460 226 485 278 575 278 C 665 278 690 220 790 222 "
        "C 890 224 915 272 1005 268 L 1155 268"
    )
    sector1 = "M 45 268 L 210 268 C 280 268 300 226 380 226"
    sector2 = "M 380 226 C 460 226 485 278 575 278 C 665 278 690 220 790 222"
    sector3 = "M 790 222 C 890 224 915 272 1005 268 L 1155 268"

    # 5 Red starting lights gantry (authentic sequential illumination -> lights out!)
    lights_svg = []
    for i in range(5):
        cx = 928 + i * 44
        t_on = round(0.10 + i * 0.10, 2)
        lights_svg.append(
            f'<rect x="{cx - 16}" y="46" width="32" height="54" rx="7" fill="#090c11" stroke="#2c3545" stroke-width="1.5"/>'
            f'<circle cx="{cx}" cy="61" r="7" fill="#1d222b"/>'
            f'<circle cx="{cx}" cy="84" r="9.5" fill="#2a1618">'
            f'<animate attributeName="fill" dur="5.6s" repeatCount="indefinite" calcMode="discrete" '
            f'values="#2a1618;{RED};#2a1618" keyTimes="0;{t_on};0.78"/>'
            f'</circle>'
            f'<circle cx="{cx}" cy="84" r="11" fill="{RED}" opacity="0" filter="url(#hdr-glow-red)">'
            f'<animate attributeName="opacity" dur="5.6s" repeatCount="indefinite" calcMode="discrete" '
            f'values="0;0.75;0" keyTimes="0;{t_on};0.78"/>'
            f'</circle>'
        )

    radio_lines = [
        "&gt; STATUS: EXCAVATING LEGACY C WITH EXHUME [TREE-SITTER]",
        "&gt; ML TELEMETRY: F1 PIT STOP PREDICTOR · ROC-AUC 0.994",
        "&gt; BANDWIDTH: NEURAL-CAST · 98% REDUCTION (&lt;20 KBPS)",
        "&gt; OBJECTIVE: SUMMER 2028 SWE INTERNSHIP · EUROPE",
    ]
    radio_svg = []
    n = len(radio_lines)
    for idx, line in enumerate(radio_lines):
        vals = ";".join("1" if j == idx else "0" for j in range(n))
        radio_svg.append(
            f'<text x="72" y="182" font-family="{FONT_MONO}" font-size="14.5" font-weight="600" '
            f'fill="{CYAN}" letter-spacing="0.4" opacity="{"1" if idx == 0 else "0"}">'
            f'{line}'
            f'<animate attributeName="opacity" dur="14s" repeatCount="indefinite" calcMode="discrete" values="{vals}"/>'
            f'</text>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 320" width="1200" height="320" role="img" aria-label="{esc(name)} — F1 Pit Wall Header">
  {carbon_defs("hdr")}
  <defs>
    <clipPath id="hdr-clip"><rect width="1200" height="320" rx="18"/></clipPath>
    <linearGradient id="hdr-sheen" x1="-100%" y1="0%" x2="0%" y2="0%">
      <stop offset="0%" stop-color="#ffffff" stop-opacity="0"/>
      <stop offset="50%" stop-color="#ffffff" stop-opacity="0.24"/>
      <stop offset="100%" stop-color="#ffffff" stop-opacity="0"/>
      <animate attributeName="x1" values="-100%;200%" dur="4.8s" repeatCount="indefinite"/>
      <animate attributeName="x2" values="0%;300%" dur="4.8s" repeatCount="indefinite"/>
    </linearGradient>
    <radialGradient id="hdr-rad-red" cx="12%" cy="18%" r="48%">
      <stop offset="0%" stop-color="{RED}" stop-opacity="0.26"/>
      <stop offset="100%" stop-color="{RED}" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="hdr-rad-cyan" cx="88%" cy="80%" r="42%">
      <stop offset="0%" stop-color="{CYAN}" stop-opacity="0.16"/>
      <stop offset="100%" stop-color="{CYAN}" stop-opacity="0"/>
    </radialGradient>
  </defs>

  <g clip-path="url(#hdr-clip)">
    <!-- Carbon Fiber Chassis -->
    <rect width="1200" height="320" fill="url(#hdr-carbon)"/>
    <rect width="1200" height="320" fill="url(#hdr-rad-red)"/>
    <rect width="1200" height="320" fill="url(#hdr-rad-cyan)"/>

    <!-- Diagonal Livery Speed Slashes -->
    <polygon points="820,0 872,0 742,320 690,320" fill="{RED}" opacity="0.09"/>
    <polygon points="884,0 906,0 776,320 754,320" fill="#ffffff" opacity="0.03"/>
    <polygon points="916,0 932,0 802,320 786,320" fill="{CYAN}" opacity="0.06"/>

    <!-- Ghost Car Number Watermark -->
    <text x="645" y="182" font-family="{FONT_SANS}" font-size="168" font-weight="900" font-style="italic"
          fill="#ffffff" opacity="0.035" letter-spacing="-6">43</text>

    <!-- Subtle Technical Hairline Grid -->
    <g stroke="#1b2432" stroke-width="1" opacity="0.45">
      <line x1="0" y1="38" x2="1200" y2="38"/>
      <line x1="0" y1="205" x2="1200" y2="205"/>
      <line x1="876" y1="38" x2="876" y2="205"/>
    </g>

    <!-- Top Broadcast Bar -->
    <rect width="1200" height="38" fill="#06090e" opacity="0.92"/>
    <rect x="0" y="0" width="8" height="38" fill="{RED}"/>
    <circle cx="28" cy="19" r="4.5" fill="{RED}">
      <animate attributeName="opacity" values="1;0.25;1" dur="1.3s" repeatCount="indefinite"/>
    </circle>
    <text x="42" y="23.5" font-family="{FONT_MONO}" font-size="11.5" font-weight="700" fill="{TEXT}" letter-spacing="2">
      PIT WALL LIVE  //  SCUDERIA DEV
    </text>
    <text x="360" y="23.5" font-family="{FONT_MONO}" font-size="11" fill="{TEXT_DIM}" letter-spacing="1.4">
      IND · CSE (AI/ML) · SYSTEMS &amp; TELEMETRY
    </text>
    <text x="1170" y="23.5" text-anchor="end" font-family="{FONT_MONO}" font-size="11" fill="{GREEN}" letter-spacing="1.2">
      ● {repos_count} REPOS · {total_contrib} COMMITS/YR · {esc(updated)}
    </text>

    <!-- Car Number Badge -->
    <g transform="translate(52, 60)">
      <polygon points="8,0 66,0 56,56 0,56" fill="{RED}"/>
      <polygon points="68,0 74,0 64,56 58,56" fill="{PURPLE}"/>
      <text x="33" y="40" text-anchor="middle" font-family="{FONT_SANS}" font-size="30" font-weight="900"
            font-style="italic" fill="#ffffff" letter-spacing="-1">43</text>
    </g>

    <!-- Driver Title + Metallic Sweep -->
    <text x="142" y="106" font-family="{FONT_SANS}" font-size="56" font-weight="900" font-style="italic"
          fill="{TEXT}" letter-spacing="2.2">{esc(name)}</text>
    <text x="142" y="106" font-family="{FONT_SANS}" font-size="56" font-weight="900" font-style="italic"
          fill="url(#hdr-sheen)" letter-spacing="2.2">{esc(name)}</text>

    <!-- Role Ribbon -->
    <rect x="144" y="118" width="4" height="17" fill="{RED}"/>
    <text x="157" y="131" font-family="{FONT_MONO}" font-size="13.5" font-weight="700" fill="{TEXT_DIM}" letter-spacing="1.8">
      DEV <tspan fill="{RED}">//</tspan> SOFTWARE &amp; ML ENGINEER <tspan fill="{CYAN}">//</tspan> SECOND-YEAR CSE @ INDIA
    </text>

    <!-- Team Radio Console Box -->
    <rect x="52" y="156" width="796" height="38" rx="6" fill="#0b1018" stroke="{BORDER_BRIGHT}" stroke-width="1"/>
    <rect x="52" y="156" width="4" height="38" rx="2" fill="{CYAN}"/>
    <text x="832" y="179" text-anchor="end" font-family="{FONT_MONO}" font-size="10" font-weight="700"
          fill="{TEXT_MUTED}" letter-spacing="1.5">TEAM RADIO</text>
    {"".join(radio_svg)}

    <!-- Starting Lights Gantry -->
    <g>
      <rect x="900" y="42" width="248" height="10" rx="3" fill="#181f2b" stroke="#2f3a4d" stroke-width="1"/>
      <text x="1024" y="122" text-anchor="middle" font-family="{FONT_MONO}" font-size="11.5" font-weight="700"
            fill="{TEXT_DIM}" letter-spacing="2.4">
        LIGHTS OUT <tspan fill="{RED}">■</tspan>
        <animate attributeName="opacity" values="0.65;1;0.65" dur="2.8s" repeatCount="indefinite"/>
      </text>
      {"".join(lights_svg)}
    </g>

    <!-- Quick Spec Strip Under Lights -->
    <g transform="translate(902, 146)">
      <rect width="78" height="48" rx="6" fill="#0b1018" stroke="{BORDER}"/>
      <text x="39" y="17" text-anchor="middle" font-family="{FONT_MONO}" font-size="9.5" fill="{TEXT_MUTED}" letter-spacing="1">SECTOR</text>
      <text x="39" y="38" text-anchor="middle" font-family="{FONT_MONO}" font-size="18" font-weight="800" fill="{PURPLE}">S3 PB</text>

      <rect x="86" width="76" height="48" rx="6" fill="#0b1018" stroke="{BORDER}"/>
      <text x="124" y="17" text-anchor="middle" font-family="{FONT_MONO}" font-size="9.5" fill="{TEXT_MUTED}" letter-spacing="1">MODE</text>
      <text x="124" y="38" text-anchor="middle" font-family="{FONT_MONO}" font-size="18" font-weight="800" fill="{GREEN}">DRS</text>

      <rect x="170" width="78" height="48" rx="6" fill="#0b1018" stroke="{BORDER}"/>
      <text x="209" y="17" text-anchor="middle" font-family="{FONT_MONO}" font-size="9.5" fill="{TEXT_MUTED}" letter-spacing="1">TARGET</text>
      <text x="209" y="38" text-anchor="middle" font-family="{FONT_MONO}" font-size="18" font-weight="800" fill="{AMBER}">EU'28</text>
    </g>

    <!-- Sector Labels Along Circuit -->
    <text x="170" y="219" font-family="{FONT_MONO}" font-size="9.5" font-weight="700" fill="{RED}" opacity="0.85" letter-spacing="1.5">S1 · C / SYSTEMS</text>
    <text x="530" y="219" font-family="{FONT_MONO}" font-size="9.5" font-weight="700" fill="{CYAN}" opacity="0.85" letter-spacing="1.5">S2 · AI / TELEMETRY</text>
    <text x="900" y="219" font-family="{FONT_MONO}" font-size="9.5" font-weight="700" fill="{PURPLE}" opacity="0.85" letter-spacing="1.5">S3 · FULL STACK</text>

    <!-- Asphalt Circuit Track -->
    <path d="{track_path}" fill="none" stroke="#18202c" stroke-width="26" stroke-linecap="round"/>
    <path d="{track_path}" fill="none" stroke="#283344" stroke-width="22" stroke-linecap="round"/>
    <path d="{track_path}" fill="none" stroke="#11161f" stroke-width="18" stroke-linecap="round"/>

    <!-- Kerb Sector Accents -->
    <path d="{sector1}" fill="none" stroke="{RED}" stroke-width="2.5" opacity="0.72" stroke-linecap="round"/>
    <path d="{sector2}" fill="none" stroke="{CYAN}" stroke-width="2.5" opacity="0.72" stroke-linecap="round"/>
    <path d="{sector3}" fill="none" stroke="{PURPLE}" stroke-width="2.5" opacity="0.72" stroke-linecap="round"/>

    <!-- Animated Center Racing Line -->
    <path d="{track_path}" fill="none" stroke="#dbe5f4" stroke-width="1.6" stroke-dasharray="10 14" opacity="0.45">
      <animate attributeName="stroke-dashoffset" from="0" to="-48" dur="0.7s" repeatCount="indefinite"/>
    </path>

    <!-- Checkered Start/Finish Strip -->
    <g transform="translate(88, 256)" opacity="0.9">
      <rect x="0" y="0" width="4" height="6" fill="#fff"/><rect x="4" y="0" width="4" height="6" fill="#111"/>
      <rect x="0" y="6" width="4" height="6" fill="#111"/><rect x="4" y="6" width="4" height="6" fill="#fff"/>
      <rect x="0" y="12" width="4" height="6" fill="#fff"/><rect x="4" y="12" width="4" height="6" fill="#111"/>
      <rect x="0" y="18" width="4" height="6" fill="#111"/><rect x="4" y="18" width="4" height="6" fill="#fff"/>
    </g>

    <!-- Detailed Top-Down F1 Car Riding the Racing Line -->
    <g>
      <!-- Slipstream Trail -->
      <line x1="-54" y1="0" x2="-24" y2="0" stroke="{CYAN}" stroke-width="2" opacity="0.65"/>
      <line x1="-46" y1="-6" x2="-22" y2="-6" stroke="{RED}" stroke-width="1.4" opacity="0.5"/>
      <line x1="-46" y1="6" x2="-22" y2="6" stroke="{RED}" stroke-width="1.4" opacity="0.5"/>
      <!-- Tyres (rear wider than front) -->
      <rect x="-21" y="-13.5" width="11" height="6" rx="2" fill="#0c0e12" stroke="#9aa8bd" stroke-width="0.9"/>
      <rect x="-21" y="7.5" width="11" height="6" rx="2" fill="#0c0e12" stroke="#9aa8bd" stroke-width="0.9"/>
      <rect x="9" y="-12" width="9" height="5" rx="1.8" fill="#0c0e12" stroke="#9aa8bd" stroke-width="0.9"/>
      <rect x="9" y="7" width="9" height="5" rx="1.8" fill="#0c0e12" stroke="#9aa8bd" stroke-width="0.9"/>
      <!-- Rear Wing -->
      <rect x="-26" y="-11" width="5" height="22" rx="1" fill="#161b24" stroke="{RED}" stroke-width="1.2"/>
      <!-- Sculpted Chassis / Sidepods -->
      <path d="M -22 -6.5 L -6 -8.5 L 6 -4.5 L 22 -2.2 L 22 2.2 L 6 4.5 L -6 8.5 L -22 6.5 Z" fill="{RED}"/>
      <!-- Livery Accent Stripe -->
      <path d="M -18 -2 L 18 -1 L 18 1 L -18 2 Z" fill="#ffffff" opacity="0.88"/>
      <!-- Cockpit & Halo -->
      <ellipse cx="-2" cy="0" rx="5.5" ry="3" fill="#0d1117"/>
      <circle cx="-1" cy="0" r="2.2" fill="#ffd600"/>
      <!-- Front Wing -->
      <path d="M 19 -11 L 24 -9.5 L 24 9.5 L 19 11 L 21 0 Z" fill="{RED_SOFT}" stroke="#fff" stroke-width="0.6"/>
      <!-- Rain Light -->
      <circle cx="-26.5" cy="0" r="2.2" fill="#ff3300" filter="url(#hdr-glow-red)">
        <animate attributeName="opacity" values="1;0.2;1" dur="0.35s" repeatCount="indefinite"/>
      </circle>
      <animateMotion dur="4.4s" repeatCount="indefinite" rotate="auto" path="{track_path}"/>
    </g>

    <!-- Bottom Neon Edge Line -->
    <rect x="0" y="316" width="1200" height="4" fill="url(#hdr-redline)"/>
  </g>
  <rect x="0.75" y="0.75" width="1198.5" height="318.5" rx="17.5" fill="none" stroke="{BORDER_BRIGHT}" stroke-width="1.5"/>
</svg>
"""


def build_section_bar(prefix: str, index: str, title: str, subtitle: str, accent: str = RED) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 54" width="1200" height="54" role="img" aria-label="{esc(title)}">
  <defs>
    <linearGradient id="{prefix}-line" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{accent}"/>
      <stop offset="35%" stop-color="{accent}" stop-opacity="0.55"/>
      <stop offset="100%" stop-color="{BORDER}" stop-opacity="0.15"/>
    </linearGradient>
  </defs>
  <rect width="1200" height="54" rx="10" fill="{BG_PANEL}" stroke="{BORDER}" stroke-width="1"/>
  <polygon points="0,10 10,0 64,0 50,54 0,54" fill="{accent}"/>
  <text x="27" y="33" text-anchor="middle" font-family="{FONT_MONO}" font-size="16" font-weight="800" fill="#ffffff">{esc(index)}</text>
  <text x="74" y="34" font-family="{FONT_SANS}" font-size="22" font-weight="900" font-style="italic" fill="{TEXT}" letter-spacing="1.8">{esc(title)}</text>
  <text x="1174" y="32" text-anchor="end" font-family="{FONT_MONO}" font-size="11.5" font-weight="700" fill="{TEXT_DIM}" letter-spacing="1.5">{esc(subtitle)}</text>
  <rect x="64" y="51" width="1120" height="3" fill="url(#{prefix}-line)"/>
</svg>
"""


def build_telemetry_dashboard(data: dict[str, Any]) -> str:
    languages: dict[str, int] = data.get("languages", {})
    contrib = data.get("contributions", {})
    profile = data.get("profile", {})
    repos = data.get("repos", [])

    total_bytes = sum(languages.values()) or 1
    sorted_langs = sorted(languages.items(), key=lambda kv: kv[1], reverse=True)
    top_langs = sorted_langs[:5]
    if len(sorted_langs) > 5:
        other_sum = sum(v for _, v in sorted_langs[5:])
        if other_sum > 0:
            top_langs.append(("Other", other_sum))

    # Left panel stacked bar + rows
    bar_x, bar_y, bar_w, bar_h = 34, 88, 338, 16
    seg_svg = []
    cx = bar_x
    for lang, b in top_langs:
        w = max(4.0, bar_w * (b / total_bytes))
        if cx + w > bar_x + bar_w:
            w = (bar_x + bar_w) - cx
        col = LANG_COLORS.get(lang, LANG_COLORS["Other"])
        seg_svg.append(f'<rect x="{cx:.1f}" y="{bar_y}" width="{w:.1f}" height="{bar_h}" fill="{col}"/>')
        cx += w

    lang_rows = []
    for i, (lang, b) in enumerate(top_langs[:6]):
        y = 132 + i * 28
        pct = 100.0 * b / total_bytes
        kb = b / 1024.0
        col = LANG_COLORS.get(lang, LANG_COLORS["Other"])
        fill_w = max(4.0, 108.0 * (pct / 100.0))
        lang_rows.append(
            f'<circle cx="42" cy="{y - 4}" r="5" fill="{col}"/>'
            f'<text x="56" y="{y}" font-family="{FONT_MONO}" font-size="12.5" font-weight="700" fill="{TEXT}">{esc(lang)}</text>'
            f'<rect x="150" y="{y - 9.5}" width="108" height="9" rx="4" fill="#182130"/>'
            f'<rect x="150" y="{y - 9.5}" width="{fill_w:.1f}" height="9" rx="4" fill="{col}">'
            f'<animate attributeName="width" from="0" to="{fill_w:.1f}" dur="1.1s" fill="freeze"/>'
            f'</rect>'
            f'<text x="372" y="{y}" text-anchor="end" font-family="{FONT_MONO}" font-size="11.5" fill="{TEXT_DIM}">{pct:4.1f}% · {kb:3.0f}K</text>'
        )

    # Center panel: Real 52-week contribution telemetry sparkline
    weekly = contrib.get("weekly", [])
    if not weekly:
        weekly = [{"week": f"w{i}", "count": 0} for i in range(52)]
    counts = [w["count"] for w in weekly]
    max_c = max(counts) if max(counts) > 0 else 1

    gx, gy, gw, gh = 432, 166, 468, 104
    pts = []
    for i, c in enumerate(counts):
        px = gx + (gw * i / max(1, len(counts) - 1))
        py = gy + gh - (gh * (c / max_c) * 0.78)
        pts.append((px, py))

    line_d = "M " + " L ".join(f"{px:.1f} {py:.1f}" for px, py in pts)
    area_d = line_d + f" L {gx + gw:.1f} {gy + gh:.1f} L {gx:.1f} {gy + gh:.1f} Z"

    # Subtle gridlines inside chart
    grid_lines = []
    for g in range(4):
        ly = gy + gh * g / 3
        grid_lines.append(f'<line x1="{gx}" y1="{ly:.1f}" x2="{gx + gw}" y2="{ly:.1f}" stroke="#1c2635" stroke-width="1" stroke-dasharray="3 5"/>')

    # Peak marker
    peak_idx = counts.index(max(counts))
    peak_x, peak_y = pts[peak_idx]
    peak_val = counts[peak_idx]

    total_contrib = int(contrib.get("total", 0))
    active_days = int(contrib.get("active_days", 0))
    longest_streak = int(contrib.get("longest_streak", 0))
    current_streak = int(contrib.get("current_streak", 0))
    peak_day = int(contrib.get("peak_day_count", 0))

    # Right panel: 3 circular HUD telemetry gauges
    total_stars = sum(int(r.get("stargazers_count", 0)) for r in repos)
    repo_count = len([r for r in repos if not r.get("archived")])
    followers = int(profile.get("followers", 0))
    code_kb = total_bytes / 1024.0

    def gauge(cx: int, cy: int, r: int, frac: float, color: str, value: str, label: str, sub: str) -> str:
        circ = 2 * math.pi * r
        frac = max(0.08, min(1.0, frac))
        offset = circ * (1.0 - frac)
        return (
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="#182230" stroke-width="8"/>'
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{color}" stroke-width="8" '
            f'stroke-linecap="round" stroke-dasharray="{circ:.1f}" stroke-dashoffset="{offset:.1f}" '
            f'transform="rotate(-90 {cx} {cy})">'
            f'<animate attributeName="stroke-dashoffset" from="{circ:.1f}" to="{offset:.1f}" dur="1.3s" fill="freeze"/>'
            f'</circle>'
            f'<text x="{cx}" y="{cy + 6}" text-anchor="middle" font-family="{FONT_MONO}" font-size="18" font-weight="800" fill="{TEXT}">{esc(value)}</text>'
            f'<text x="{cx}" y="{cy + 52}" text-anchor="middle" font-family="{FONT_MONO}" font-size="10.5" font-weight="700" fill="{TEXT_DIM}" letter-spacing="1.2">{esc(label)}</text>'
            f'<text x="{cx}" y="{cy + 66}" text-anchor="middle" font-family="{FONT_MONO}" font-size="9.5" fill="{TEXT_MUTED}">{esc(sub)}</text>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 326" width="1200" height="326" role="img" aria-label="Live GitHub Pit Wall Telemetry">
  {carbon_defs("tel")}
  <defs>
    <clipPath id="tel-barclip"><rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="8"/></clipPath>
    <linearGradient id="tel-area" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{CYAN}" stop-opacity="0.40"/>
      <stop offset="100%" stop-color="{CYAN}" stop-opacity="0.0"/>
    </linearGradient>
    <linearGradient id="tel-stroke" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{RED}"/>
      <stop offset="55%" stop-color="{CYAN}"/>
      <stop offset="100%" stop-color="{PURPLE}"/>
    </linearGradient>
  </defs>

  <rect width="1200" height="326" rx="14" fill="url(#tel-carbon)" stroke="{BORDER_BRIGHT}" stroke-width="1.2"/>
  <rect width="1200" height="326" rx="14" fill="url(#tel-topglow)"/>

  <!-- PANEL 1: POWER UNIT (LANGUAGES) -->
  <rect x="18" y="18" width="374" height="290" rx="12" fill="{BG_PANEL}" stroke="{BORDER}" stroke-width="1"/>
  <rect x="18" y="18" width="374" height="4" rx="2" fill="{RED}"/>
  <text x="34" y="48" font-family="{FONT_MONO}" font-size="11.5" font-weight="800" fill="{RED}" letter-spacing="1.8">POWER UNIT MIX</text>
  <text x="372" y="48" text-anchor="end" font-family="{FONT_MONO}" font-size="10.5" fill="{TEXT_MUTED}">{code_kb:.0f} KB TRACKED</text>
  <text x="34" y="72" font-family="{FONT_SANS}" font-size="17" font-weight="800" fill="{TEXT}">Codebase Displacement</text>
  <g clip-path="url(#tel-barclip)">
    <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" fill="#182130"/>
    {"".join(seg_svg)}
  </g>
  {"".join(lang_rows)}

  <!-- PANEL 2: RACE PACE (CONTRIBUTION TELEMETRY) -->
  <rect x="408" y="18" width="516" height="290" rx="12" fill="{BG_PANEL}" stroke="{BORDER}" stroke-width="1"/>
  <rect x="408" y="18" width="516" height="4" rx="2" fill="{CYAN}"/>
  <text x="428" y="48" font-family="{FONT_MONO}" font-size="11.5" font-weight="800" fill="{CYAN}" letter-spacing="1.8">RACE PACE TELEMETRY</text>
  <text x="904" y="48" text-anchor="end" font-family="{FONT_MONO}" font-size="10.5" fill="{GREEN}">● 52-WEEK LIVE</text>

  <!-- 4 Stat Tiles -->
  <g transform="translate(428, 66)">
    <rect width="110" height="58" rx="7" fill="{BG_ELEVATED}" stroke="{BORDER}"/>
    <text x="12" y="20" font-family="{FONT_MONO}" font-size="9.5" fill="{TEXT_MUTED}" letter-spacing="1">LAPS (1Y)</text>
    <text x="12" y="46" font-family="{FONT_MONO}" font-size="22" font-weight="800" fill="{TEXT}">{total_contrib}</text>

    <rect x="120" width="110" height="58" rx="7" fill="{BG_ELEVATED}" stroke="{BORDER}"/>
    <text x="132" y="20" font-family="{FONT_MONO}" font-size="9.5" fill="{TEXT_MUTED}" letter-spacing="1">ACTIVE DAYS</text>
    <text x="132" y="46" font-family="{FONT_MONO}" font-size="22" font-weight="800" fill="{CYAN}">{active_days}</text>

    <rect x="240" width="110" height="58" rx="7" fill="{BG_ELEVATED}" stroke="{BORDER}"/>
    <text x="252" y="20" font-family="{FONT_MONO}" font-size="9.5" fill="{TEXT_MUTED}" letter-spacing="1">BEST STINT</text>
    <text x="252" y="46" font-family="{FONT_MONO}" font-size="22" font-weight="800" fill="{PURPLE}">{longest_streak}d</text>

    <rect x="360" width="112" height="58" rx="7" fill="{BG_ELEVATED}" stroke="{BORDER}"/>
    <text x="372" y="20" font-family="{FONT_MONO}" font-size="9.5" fill="{TEXT_MUTED}" letter-spacing="1">PEAK / DAY</text>
    <text x="372" y="46" font-family="{FONT_MONO}" font-size="22" font-weight="800" fill="{GREEN}">{peak_day}</text>
  </g>

  <text x="432" y="148" font-family="{FONT_MONO}" font-size="10.5" fill="{TEXT_DIM}" letter-spacing="1">
    WEEKLY THROTTLE TRACE (COMMITS / WEEK)
  </text>
  <text x="900" y="148" text-anchor="end" font-family="{FONT_MONO}" font-size="10" fill="{PURPLE}">
    CUR STREAK: {current_streak}d
  </text>

  {"".join(grid_lines)}
  <path d="{area_d}" fill="url(#tel-area)"/>
  <path d="{line_d}" fill="none" stroke="url(#tel-stroke)" stroke-width="2.6" stroke-linejoin="round" stroke-linecap="round"/>

  <!-- Peak Marker -->
  <circle cx="{peak_x:.1f}" cy="{peak_y:.1f}" r="5" fill="{PURPLE}" stroke="#fff" stroke-width="1.5" filter="url(#tel-glow-purple)"/>
  <rect x="{min(max(gx, peak_x - 28), gx + gw - 58):.1f}" y="{max(gy - 10, peak_y - 28):.1f}" width="56" height="17" rx="4" fill="#131022" stroke="{PURPLE}" stroke-width="1"/>
  <text x="{min(max(gx + 28, peak_x), gx + gw - 30):.1f}" y="{max(gy + 2, peak_y - 16):.1f}" text-anchor="middle"
        font-family="{FONT_MONO}" font-size="9.5" font-weight="800" fill="{PURPLE}">PB {peak_val}</text>

  <!-- Animated Scanline Cursor -->
  <line x1="{gx}" y1="{gy}" x2="{gx}" y2="{gy + gh}" stroke="{CYAN}" stroke-width="1.5" opacity="0.55">
    <animate attributeName="x1" values="{gx};{gx + gw};{gx}" dur="9s" repeatCount="indefinite"/>
    <animate attributeName="x2" values="{gx};{gx + gw};{gx}" dur="9s" repeatCount="indefinite"/>
  </line>

  <text x="{gx}" y="{gy + gh + 20}" font-family="{FONT_MONO}" font-size="9.5" fill="{TEXT_MUTED}">52W AGO</text>
  <text x="{gx + gw / 2:.0f}" y="{gy + gh + 20}" text-anchor="middle" font-family="{FONT_MONO}" font-size="9.5" fill="{TEXT_MUTED}">MID-SEASON</text>
  <text x="{gx + gw}" y="{gy + gh + 20}" text-anchor="end" font-family="{FONT_MONO}" font-size="9.5" fill="{TEXT_MUTED}">NOW</text>

  <!-- PANEL 3: STEERING HUD GAUGES -->
  <rect x="940" y="18" width="242" height="290" rx="12" fill="{BG_PANEL}" stroke="{BORDER}" stroke-width="1"/>
  <rect x="940" y="18" width="242" height="4" rx="2" fill="{PURPLE}"/>
  <text x="958" y="48" font-family="{FONT_MONO}" font-size="11.5" font-weight="800" fill="{PURPLE}" letter-spacing="1.8">ERS / HUD CLUSTER</text>

  {gauge(1006, 114, 34, repo_count / 15.0, RED, str(repo_count), "REPOS", "PUBLIC")}
  {gauge(1116, 114, 34, min(1.0, active_days / 120.0), CYAN, f"{active_days}", "ACTIVE", "DAYS / 1Y")}
  {gauge(1006, 224, 34, min(1.0, total_contrib / 500.0), GREEN, str(total_contrib), "OUTPUT", "CONTRIBS")}
  {gauge(1116, 224, 34, max(0.18, (followers + total_stars) / 25.0), AMBER, f"{followers}/{total_stars}", "GRID", "FOL / ★")}
</svg>
"""


def build_race_control(data: dict[str, Any]) -> str:
    f1 = data.get("f1", {})
    repos = data.get("repos", [])
    user = data.get("profile", {}).get("login", "cdevansh043")

    next_race = f1.get("next_race")
    last_race = f1.get("last_race")
    season = f1.get("season", datetime.now(timezone.utc).year)
    drivers = f1.get("driver_standings", [])[:3]
    constructors = f1.get("constructor_standings", [])[:3]

    # Top banner status inside Left Panel (Next GP vs Season Finale)
    if next_race:
        days = int(next_race.get("days_until", 0))
        badge_txt = "LIGHTS OUT TODAY" if days == 0 else f"IN {days}D"
        badge_col = RED if days <= 3 else GREEN
        gp_headline = trunc(next_race.get("name", "Grand Prix"), 26)
        gp_sub = f"RD {next_race.get('round', '?')} · {trunc(next_race.get('circuit', ''), 28)} · {next_race.get('date', '')}"
        top_tag = "NEXT GRAND PRIX"
    elif last_race:
        badge_txt = f"RD {last_race.get('round', '')} DONE"
        badge_col = AMBER
        gp_headline = trunc(last_race.get("name", "Season Complete"), 26)
        gp_sub = f"{season} SEASON FINALE · {trunc(last_race.get('circuit', ''), 26)} · {last_race.get('date', '')}"
        top_tag = "OFF-SEASON · LAST RESULT"
    else:
        badge_txt = "STANDBY"
        badge_col = AMBER
        gp_headline = "Awaiting FIA Calendar"
        gp_sub = "Jolpica timing feed auto-syncs every 6 hours"
        top_tag = "RACE CONTROL"

    # Podium rows (from last_race)
    podium_svg = []
    if last_race and last_race.get("podium"):
        for idx, p in enumerate(last_race["podium"][:3]):
            y = 148 + idx * 30
            tc = team_color(p.get("team", ""))
            pos_col = AMBER if idx == 0 else (TEXT if idx == 1 else "#cd7f32")
            podium_svg.append(
                f'<rect x="34" y="{y - 16}" width="320" height="24" rx="4" fill="{BG_ELEVATED}"/>'
                f'<rect x="34" y="{y - 16}" width="4" height="24" rx="2" fill="{tc}"/>'
                f'<text x="52" y="{y}" font-family="{FONT_MONO}" font-size="11.5" font-weight="800" fill="{pos_col}">P{p["pos"]}</text>'
                f'<text x="82" y="{y}" font-family="{FONT_MONO}" font-size="12" font-weight="800" fill="{TEXT}">{esc(p["code"])}</text>'
                f'<text x="122" y="{y}" font-family="{FONT_SANS}" font-size="11.5" fill="{TEXT_DIM}">{esc(trunc(p.get("team", ""), 16))}</text>'
                f'<text x="342" y="{y}" text-anchor="end" font-family="{FONT_MONO}" font-size="11" fill="{TEXT}">{esc(trunc(p.get("time", ""), 13))}</text>'
            )
    else:
        podium_svg.append(
            f'<text x="34" y="160" font-family="{FONT_MONO}" font-size="12" fill="{TEXT_MUTED}">No recent race results available.</text>'
        )

    # Standings block (WDC top 3)
    wdc_svg = []
    if drivers:
        max_pts = max(float(d.get("points", 1)) for d in drivers) or 1.0
        for idx, d in enumerate(drivers):
            y = 148 + idx * 30
            tc = team_color(d.get("team", ""))
            bar_w = max(8.0, 88.0 * float(d.get("points", 0)) / max_pts)
            pts_str = f"{int(d['points'])}" if float(d["points"]).is_integer() else f"{d['points']:.1f}"
            wdc_svg.append(
                f'<rect x="372" y="{y - 16}" width="318" height="24" rx="4" fill="{BG_ELEVATED}"/>'
                f'<rect x="372" y="{y - 16}" width="4" height="24" rx="2" fill="{tc}"/>'
                f'<text x="390" y="{y}" font-family="{FONT_MONO}" font-size="11.5" font-weight="800" fill="{TEXT_DIM}">{d["pos"]}</text>'
                f'<text x="412" y="{y}" font-family="{FONT_MONO}" font-size="12" font-weight="800" fill="{TEXT}">{esc(d["code"])}</text>'
                f'<rect x="458" y="{y - 9}" width="88" height="8" rx="4" fill="#0b0f16"/>'
                f'<rect x="458" y="{y - 9}" width="{bar_w:.1f}" height="8" rx="4" fill="{tc}"/>'
                f'<text x="678" y="{y}" text-anchor="end" font-family="{FONT_MONO}" font-size="11.5" font-weight="800" fill="{TEXT}">{pts_str} <tspan fill="{TEXT_MUTED}" font-size="9.5">PTS</tspan></text>'
            )

    # Constructors mini-strip
    wcc_svg = []
    if constructors:
        for idx, c in enumerate(constructors):
            x = 34 + idx * 222
            tc = team_color(c.get("name", ""))
            pts_str = f"{int(c['points'])}" if float(c["points"]).is_integer() else f"{c['points']:.1f}"
            wcc_svg.append(
                f'<rect x="{x}" y="242" width="212" height="32" rx="6" fill="#0a0e15" stroke="{BORDER}"/>'
                f'<rect x="{x}" y="242" width="4" height="32" rx="2" fill="{tc}"/>'
                f'<text x="{x + 14}" y="262" font-family="{FONT_MONO}" font-size="11" font-weight="800" fill="{TEXT}">P{c["pos"]} {esc(trunc(c["name"].upper(), 10))}</text>'
                f'<text x="{x + 200}" y="262" text-anchor="end" font-family="{FONT_MONO}" font-size="11" font-weight="700" fill="{tc}">{pts_str}</text>'
            )

    # Right Panel: Timing Tower — Latest Repo Pushes
    pushed_repos = [r for r in repos if r.get("name", "").lower() != user.lower()][:5]
    push_rows = []
    sector_palette = [PURPLE, GREEN, CYAN, AMBER, RED_SOFT]
    sector_labels = ["S1 PB", "S2 FAST", "S3 OK", "PIT", "STINT"]
    for idx, r in enumerate(pushed_repos):
        y = 92 + idx * 38
        lang = r.get("language") or "Code"
        lcol = LANG_COLORS.get(lang, LANG_COLORS["Other"])
        scol = sector_palette[idx % len(sector_palette)]
        slabel = sector_labels[idx % len(sector_labels)]
        dt = (r.get("pushed_at") or "")[:10]
        rname = trunc(r.get("name", ""), 21)
        push_rows.append(
            f'<rect x="742" y="{y - 19}" width="422" height="31" rx="6" fill="{BG_ELEVATED}" stroke="{BORDER}"/>'
            f'<rect x="742" y="{y - 19}" width="4" height="31" rx="2" fill="{lcol}"/>'
            f'<text x="756" y="{y}" font-family="{FONT_MONO}" font-size="11.5" font-weight="800" fill="{TEXT_MUTED}">0{idx + 1}</text>'
            f'<text x="782" y="{y}" font-family="{FONT_MONO}" font-size="12.5" font-weight="700" fill="{TEXT}">{esc(rname)}</text>'
            f'<text x="988" y="{y}" text-anchor="end" font-family="{FONT_MONO}" font-size="10.5" fill="{lcol}">{esc(trunc(lang, 10))}</text>'
            f'<text x="1084" y="{y}" text-anchor="end" font-family="{FONT_MONO}" font-size="10.5" fill="{TEXT_DIM}">{esc(dt)}</text>'
            f'<rect x="1096" y="{y - 12}" width="58" height="17" rx="4" fill="{scol}" fill-opacity="0.16" stroke="{scol}" stroke-width="0.8"/>'
            f'<text x="1125" y="{y}" text-anchor="middle" font-family="{FONT_MONO}" font-size="9" font-weight="800" fill="{scol}">{slabel}</text>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 308" width="1200" height="308" role="img" aria-label="F1 Race Control and Latest Repository Pushes">
  {carbon_defs("rc")}
  <rect width="1200" height="308" rx="14" fill="url(#rc-carbon)" stroke="{BORDER_BRIGHT}" stroke-width="1.2"/>

  <!-- LEFT PANEL: F1 RACE CONTROL -->
  <rect x="18" y="18" width="690" height="272" rx="12" fill="{BG_PANEL}" stroke="{BORDER}"/>
  <rect x="18" y="18" width="690" height="4" rx="2" fill="{AMBER}"/>

  <circle cx="38" cy="43" r="4" fill="{RED}">
    <animate attributeName="opacity" values="1;0.2;1" dur="1.4s" repeatCount="indefinite"/>
  </circle>
  <text x="50" y="47" font-family="{FONT_MONO}" font-size="11.5" font-weight="800" fill="{AMBER}" letter-spacing="1.6">{esc(top_tag)}</text>
  <rect x="576" y="31" width="114" height="22" rx="5" fill="{badge_col}" fill-opacity="0.16" stroke="{badge_col}" stroke-width="1"/>
  <text x="633" y="46" text-anchor="middle" font-family="{FONT_MONO}" font-size="10" font-weight="800" fill="{badge_col}" letter-spacing="0.8">{esc(badge_txt)}</text>

  <text x="34" y="80" font-family="{FONT_SANS}" font-size="25" font-weight="900" font-style="italic" fill="{TEXT}" letter-spacing="0.6">{esc(gp_headline)}</text>
  <text x="34" y="100" font-family="{FONT_MONO}" font-size="11" fill="{TEXT_DIM}">{esc(gp_sub)}</text>

  <text x="34" y="124" font-family="{FONT_MONO}" font-size="10" font-weight="700" fill="{TEXT_MUTED}" letter-spacing="1.3">LAST PODIUM ({esc(season)})</text>
  <text x="372" y="124" font-family="{FONT_MONO}" font-size="10" font-weight="700" fill="{TEXT_MUTED}" letter-spacing="1.3">WDC TOP 3 ({esc(season)})</text>

  {"".join(podium_svg)}
  {"".join(wdc_svg)}

  <text x="34" y="233" font-family="{FONT_MONO}" font-size="9.5" font-weight="700" fill="{TEXT_MUTED}" letter-spacing="1.3">CONSTRUCTORS CHAMPIONSHIP</text>
  {"".join(wcc_svg)}

  <!-- RIGHT PANEL: TIMING TOWER (LATEST PUSHES) -->
  <rect x="724" y="18" width="458" height="272" rx="12" fill="{BG_PANEL}" stroke="{BORDER}"/>
  <rect x="724" y="18" width="458" height="4" rx="2" fill="{GREEN}"/>

  <text x="742" y="47" font-family="{FONT_MONO}" font-size="11.5" font-weight="800" fill="{GREEN}" letter-spacing="1.6">TIMING TOWER · LATEST PUSHES</text>
  <text x="1164" y="47" text-anchor="end" font-family="{FONT_MONO}" font-size="10" fill="{TEXT_MUTED}">LIVE GIT</text>

  <text x="756" y="67" font-family="{FONT_MONO}" font-size="9.5" fill="{TEXT_MUTED}">POS</text>
  <text x="782" y="67" font-family="{FONT_MONO}" font-size="9.5" fill="{TEXT_MUTED}">REPOSITORY</text>
  <text x="988" y="67" text-anchor="end" font-family="{FONT_MONO}" font-size="9.5" fill="{TEXT_MUTED}">LANG</text>
  <text x="1084" y="67" text-anchor="end" font-family="{FONT_MONO}" font-size="9.5" fill="{TEXT_MUTED}">PUSHED</text>
  <text x="1125" y="67" text-anchor="middle" font-family="{FONT_MONO}" font-size="9.5" fill="{TEXT_MUTED}">SEC</text>

  {"".join(push_rows)}
</svg>
"""


def build_stint_strategy(data: dict[str, Any]) -> str:
    # Dynamic marker between Jan 1, 2025 and Jul 1, 2028
    start = date(2025, 1, 1)
    end = date(2028, 7, 1)
    today = datetime.now(timezone.utc).date()
    frac = max(0.02, min(0.98, (today - start).days / (end - start).days))
    bar_x, bar_w = 50, 1100
    mx = bar_x + bar_w * frac

    # Segment widths summing to 1100
    stints = [
        ("STINT 1", "HARD [H]", "2025 · FOUNDATIONS", "C · DSA · Mini Compiler", "#e2e8f0", 314),
        ("STINT 2", "MEDIUM [M]", "2026 · ML & SYSTEMS", "Neural-Cast · F1 ML · Exhume", AMBER, 344),
        ("STINT 3", "SOFT [S]", "2027 · QUALIFYING", "Chronos Pit Wall · OS/Research", RED, 314),
        ("FINISH", "FLAG", "2028", "EU SWE", GREEN, 128),
    ]

    seg_svg = []
    cx = bar_x
    for idx, (tag, comp, yrs, desc, col, w) in enumerate(stints):
        seg_svg.append(
            f'<rect x="{cx + 2}" y="70" width="{w - 4}" height="18" rx="6" fill="{col}" opacity="0.92"/>'
            f'<text x="{cx + w / 2:.1f}" y="83" text-anchor="middle" font-family="{FONT_MONO}" font-size="10" font-weight="900" fill="#090c10" letter-spacing="0.8">{esc(comp)}</text>'
            f'<text x="{cx + 8}" y="114" font-family="{FONT_MONO}" font-size="11" font-weight="800" fill="{col}">{esc(tag)} · {esc(yrs)}</text>'
            f'<text x="{cx + 8}" y="133" font-family="{FONT_SANS}" font-size="12" fill="{TEXT_DIM}">{esc(desc)}</text>'
        )
        if idx < len(stints) - 1:
            px = cx + w
            seg_svg.append(
                f'<line x1="{px}" y1="62" x2="{px}" y2="96" stroke="#ffffff" stroke-width="2" stroke-dasharray="3 3" opacity="0.6"/>'
                f'<circle cx="{px}" cy="79" r="5" fill="{BG_DEEP}" stroke="{col}" stroke-width="2"/>'
            )
        cx += w

    today_label = today.strftime("%b %Y").upper()
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 176" width="1200" height="176" role="img" aria-label="2025 to 2028 Engineering Stint Strategy">
  {carbon_defs("str")}
  <rect width="1200" height="176" rx="14" fill="url(#str-carbon)" stroke="{BORDER_BRIGHT}" stroke-width="1.2"/>
  <rect x="18" y="16" width="1164" height="144" rx="10" fill="{BG_PANEL}" stroke="{BORDER}"/>

  <text x="50" y="42" font-family="{FONT_MONO}" font-size="11.5" font-weight="800" fill="{AMBER}" letter-spacing="1.8">
    RACE STRATEGY // TYRE COMPOUND ROADMAP (2025 → SUMMER 2028)
  </text>
  <text x="1150" y="42" text-anchor="end" font-family="{FONT_MONO}" font-size="10.5" fill="{GREEN}">
    ● LIVE LAP MARKER: {esc(today_label)}
  </text>

  {"".join(seg_svg)}

  <!-- Dynamic Live Position Cursor -->
  <line x1="{mx:.1f}" y1="54" x2="{mx:.1f}" y2="97" stroke="{CYAN}" stroke-width="2.5"/>
  <polygon points="{mx - 6:.1f},52 {mx + 6:.1f},52 {mx:.1f},62" fill="{CYAN}">
    <animate attributeName="opacity" values="1;0.45;1" dur="1.5s" repeatCount="indefinite"/>
  </polygon>
  <text x="{mx:.1f}" y="151" text-anchor="middle" font-family="{FONT_MONO}" font-size="9.5" font-weight="800" fill="{CYAN}">▲ YOU ARE HERE ({esc(today_label)})</text>
</svg>
"""


def build_footer(data: dict[str, Any]) -> str:
    updated = data.get("updated_at", "")
    # Crisp 2-row checkered strip
    sq = []
    size = 15
    cols = 1200 // size
    for r in range(2):
        for c in range(cols):
            if (r + c) % 2 == 0:
                sq.append(f'<rect x="{c * size}" y="{r * size}" width="{size}" height="{size}" fill="#e6edf6" opacity="0.88"/>')
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 104" width="1200" height="104" role="img" aria-label="Checkered Flag Footer">
  {carbon_defs("ftr")}
  <defs>
    <clipPath id="ftr-clip"><rect width="1200" height="104" rx="12"/></clipPath>
  </defs>
  <g clip-path="url(#ftr-clip)">
    <rect width="1200" height="104" fill="url(#ftr-carbon)"/>
    <rect width="1200" height="30" fill="#10151e"/>
    {"".join(sq)}
    <rect y="30" width="1200" height="3" fill="url(#ftr-redline)"/>

    <text x="600" y="61" text-anchor="middle" font-family="{FONT_MONO}" font-size="13" font-weight="700" fill="{TEXT}" letter-spacing="1.4">
      ENGINEERED BY <tspan fill="{RED}">DEVANSH CHAUHAN</tspan> (#43)  ·  PIT WALL AUTO-SYNCED VIA GITHUB ACTIONS
    </text>
    <text x="600" y="84" text-anchor="middle" font-family="{FONT_MONO}" font-size="10.5" fill="{TEXT_DIM}" letter-spacing="1.2">
      &quot;BOX BOX — SHIPPING FAST, BREAKING NOTHING.&quot;  ·  LAST TELEMETRY SYNC: {esc(updated)}
    </text>
  </g>
  <rect x="0.75" y="0.75" width="1198.5" height="102.5" rx="11.5" fill="none" stroke="{BORDER_BRIGHT}" stroke-width="1.2"/>
</svg>
"""


def generate_all(data: dict[str, Any]) -> list[Path]:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    files: dict[str, str] = {
        "header.svg": build_header(data),
        "telemetry.svg": build_telemetry_dashboard(data),
        "race_control.svg": build_race_control(data),
        "stint_strategy.svg": build_stint_strategy(data),
        "footer.svg": build_footer(data),
        "sec_garage.svg": build_section_bar("s1", "01", "THE GARAGE", "FLAGSHIP ENGINEERING BAY", RED),
        "sec_telemetry.svg": build_section_bar("s2", "02", "LIVE TELEMETRY", "POWER UNIT · COMMITS · HUD", CYAN),
        "sec_racecontrol.svg": build_section_bar("s3", "03", "RACE CONTROL", "JOLPICA F1 · LATEST PUSHES", AMBER),
        "sec_strategy.svg": build_section_bar("s4", "04", "STINT STRATEGY", "2025 → SUMMER 2028 ROADMAP", PURPLE),
        "sec_stack.svg": build_section_bar("s5", "05", "TOOLBOX & STACK", "LANGUAGES · FRAMEWORKS · TOOLS", GREEN),
        "sec_track.svg": build_section_bar("s6", "06", "CONTRIBUTION CIRCUIT", "ANIMATED LAP GRAPH", RED_SOFT),
    }
    written: list[Path] = []
    for name, svg in files.items():
        path = ASSETS_DIR / name
        path.write_text(svg.strip() + "\n", encoding="utf-8")
        written.append(path)
    return written


if __name__ == "__main__":
    data_path = Path("data/telemetry.json")
    telemetry = json.loads(data_path.read_text(encoding="utf-8")) if data_path.exists() else {}
    out = generate_all(telemetry)
    print(f"Generated {len(out)} SVGs in {ASSETS_DIR}/")
