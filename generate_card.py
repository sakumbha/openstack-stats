#!/usr/bin/env python3
"""Generate an OpenStack contribution SVG card from Stackalytics.

Styled to mirror the opensteak Stackalytics UI (https://stackalytics.opensteak.fr):
a light surface, the blue accent, a "Patch sets over time" timeline chart and a
"Projects" breakdown. The company section is intentionally omitted.

The opensteak instance no longer exposes the /api/1.0 JSON API; each page embeds
its chart data as JSON inside a <script id="chart-data"> element, which we parse.
"""
import html
import json
import os
import re
import urllib.parse
import urllib.request
from pathlib import Path

BASE = os.getenv("STACKALYTICS_BASE", "https://stackalytics.opensteak.fr")

# The opensteak instance identifies people by an internal id ("a:<number>").
PERSON = os.getenv("STACKALYTICS_PERSON", "a:38762")
USER_ID = os.getenv("STACKALYTICS_USER", "sakumbha")

# Metric. Valid: commits, loc, reviews, core_reviews, approvals, patchsets.
METRIC = os.getenv("STACKALYTICS_METRIC", "patchsets")
METRIC_LABEL = {
    "commits": "Commits", "loc": "Lines of code", "reviews": "Reviews",
    "core_reviews": "Core reviews", "approvals": "Approvals",
    "patchsets": "Patch sets",
}.get(METRIC, METRIC.title())

# Empty STACKALYTICS_RELEASES => all-time (release list auto-discovered).
_RELEASES_ENV = [
    r.strip() for r in os.getenv("STACKALYTICS_RELEASES", "").split(",")
    if r.strip()
]
ALL_TIME = not _RELEASES_ENV

# Repositories probed for the per-project breakdown (non-zero ones shown).
PROJECTS = [
    p.strip() for p in os.getenv(
        "STACKALYTICS_PROJECTS",
        ",".join([
            "openstack/manila", "openstack/glance", "openstack/glance_store",
            "openstack/glance-specs", "openstack/python-manilaclient",
            "openstack/python-glanceclient", "openstack/manila-ui",
            "openstack/manila-tempest-plugin",
        ]),
    ).split(",") if p.strip()
]

# How many recent timeline buckets to chart.
TIMELINE_LIMIT = int(os.getenv("STACKALYTICS_TIMELINE_WEEKS", "16"))

OUT = Path("card.svg")

_CHART_DATA_RE = re.compile(
    r'<script[^>]*id="chart-data"[^>]*>(.*?)</script>', re.DOTALL)
_RELEASE_RE = re.compile(r'name="release"[^>]*value="([^"]*)"')
_H1_RE = re.compile(r"<h1[^>]*>(.*?)</h1>", re.DOTALL)
_UA = {"User-Agent": "openstack-stats-card/4.0"}


def _get(url):
    req = urllib.request.Request(url, headers=_UA)
    with urllib.request.urlopen(req, timeout=30) as response:
        return response.read().decode("utf-8", "replace")


def _url(project=None):
    params = [("metric", METRIC), ("person", PERSON)]
    for release in RELEASES:
        params.append(("release", release))
    if project:
        params.append(("project", project))
    return f"{BASE}/?{urllib.parse.urlencode(params)}"


def discover_releases():
    page = _get(f"{BASE}/?metric={urllib.parse.quote(METRIC)}"
                f"&person={urllib.parse.quote(PERSON)}")
    start = page.find("releases-summary")
    segment = page[start:start + 4000] if start != -1 else page
    return [v for v in _RELEASE_RE.findall(segment) if v]


RELEASES = _RELEASES_ENV if _RELEASES_ENV else discover_releases()


def fetch_page(project=None):
    return _get(_url(project))


def chart_data(page):
    match = _CHART_DATA_RE.search(page)
    if not match:
        raise RuntimeError("No chart-data found")
    return json.loads(match.group(1))


def total_of(data):
    return sum(float(p.get("value", 0)) for p in data.get("timeline", []))


def person_name(page):
    match = _H1_RE.search(page)
    if match:
        name = html.unescape(re.sub("<[^>]+>", "", match.group(1))).strip()
        if name:
            return name
    return USER_ID


def esc(value):
    return html.escape(str(value), quote=True)


def fmt(value):
    try:
        n = float(value)
        return f"{int(n):,}" if n.is_integer() else f"{n:,.1f}"
    except Exception:
        return "0"


def project_display(repo):
    name = repo.split("/")[-1].replace("_", " ").replace("-", " ")
    specials = {"ui": "UI", "specs": "Specs"}
    return " ".join(specials.get(w, w.capitalize()) for w in name.split())


# ------------------------------------------------------------------ palette
# Dark theme with a blue -> green accent.
PAGE = "#010409"
SURFACE = "#0d1117"
PANEL = "#161b22"
BORDER = "#30363d"
TEXT = "#f0f6fc"
TEXT2 = "#c9d1d9"
MUTED = "#8b949e"
ACCENT = "#58a6ff"          # blue
ACCENT2 = "#56d364"         # green
GRID = "#21262d"
FONT = "system-ui,-apple-system,'Segoe UI',Roboto,sans-serif"


def main():
    page = fetch_page()
    data = chart_data(page)
    name = person_name(page)
    total = total_of(data)

    timeline = data.get("timeline", [])[-TIMELINE_LIMIT:]

    breakdown = []
    for repo in PROJECTS:
        value = total_of(chart_data(fetch_page(project=repo)))
        if value > 0:
            breakdown.append((project_display(repo), value))
    breakdown.sort(key=lambda x: x[1], reverse=True)
    breakdown = breakdown[:5]
    accounted = sum(v for _, v in breakdown)
    other = max(total - accounted, 0.0)
    if other > 0:
        breakdown.append(("Other", other))

    # ---- Geometry --------------------------------------------------------
    W = 860
    pad = 24
    header_h = 92
    panel_top = header_h + 12
    panel_gap = 20
    panel_w = (W - 2 * pad - panel_gap) / 2
    left_x = pad
    right_x = pad + panel_w + panel_gap
    panel_title_h = 34
    chart_h = max(120, len(breakdown) * 34 + 8)
    panel_h = panel_title_h + chart_h + 16
    H = panel_top + panel_h + 48

    # ---- Timeline chart (left panel) ------------------------------------
    tl_x = left_x + 16
    tl_y = panel_top + panel_title_h + 6
    tl_w = panel_w - 32
    tl_h = chart_h - 26
    tmax = max((float(p.get("value", 0)) for p in timeline), default=1) or 1
    n = max(len(timeline), 1)
    slot = tl_w / n
    bar_w = max(3, min(18, slot * 0.6))
    bars = []
    for i, p in enumerate(timeline):
        v = float(p.get("value", 0))
        bh = (v / tmax) * tl_h
        bx = tl_x + i * slot + (slot - bar_w) / 2
        by = tl_y + tl_h - bh
        bars.append(
            f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bar_w:.1f}" '
            f'height="{bh:.1f}" rx="2" fill="url(#accentV)"/>'
        )
    # baseline + a couple of x labels (first / last bucket)
    axis = [f'<line x1="{tl_x}" y1="{tl_y + tl_h:.1f}" x2="{tl_x + tl_w:.1f}" '
            f'y2="{tl_y + tl_h:.1f}" stroke="{GRID}"/>']
    if timeline:
        axis.append(
            f'<text x="{tl_x}" y="{tl_y + tl_h + 16:.1f}" font-family="{FONT}" '
            f'font-size="10.5" fill="{MUTED}">{esc(timeline[0]["bucket"])}</text>')
        axis.append(
            f'<text x="{tl_x + tl_w:.1f}" y="{tl_y + tl_h + 16:.1f}" '
            f'text-anchor="end" font-family="{FONT}" font-size="10.5" '
            f'fill="{MUTED}">{esc(timeline[-1]["bucket"])}</text>')

    # ---- Projects breakdown (right panel) -------------------------------
    pr_x = right_x + 16
    pr_w = panel_w - 32
    pmax = max((v for _, v in breakdown), default=1) or 1
    rows = []
    ry = panel_top + panel_title_h + 14
    for name_p, value in breakdown:
        pct = round(value / total * 100) if total else 0
        fill = max(3, int(pr_w * (value / pmax)))
        rows.append(f'''
  <text x="{pr_x}" y="{ry}" font-family="{FONT}" font-size="13.5" font-weight="600" fill="{TEXT}">{esc(name_p)}</text>
  <text x="{right_x + panel_w - 16}" y="{ry}" text-anchor="end" font-family="{FONT}" font-size="12.5" fill="{TEXT2}">{fmt(value)} · {pct}%</text>
  <rect x="{pr_x}" y="{ry + 8}" width="{pr_w}" height="8" rx="4" fill="{GRID}"/>
  <rect x="{pr_x}" y="{ry + 8}" width="{fill}" height="8" rx="4" fill="url(#accentH)"/>''')
        ry += 34

    scope = "all-time" if ALL_TIME else f"{len(RELEASES)} release" + \
        ("s" if len(RELEASES) != 1 else "")

    # Deep link to the matching view.
    link_params = [("metric", METRIC), ("release", "" if ALL_TIME else RELEASES[0])]
    if not ALL_TIME and len(RELEASES) > 1:
        link_params = [("metric", METRIC)] + [("release", r) for r in RELEASES]
    link_params += [("namespace", ""), ("project", ""),
                    ("company", ""), ("person", PERSON)]
    stats_url = f"{BASE}/?{urllib.parse.urlencode(link_params)}"

    def panel(x, title):
        return f'''
  <rect x="{x}" y="{panel_top}" width="{panel_w:.1f}" height="{panel_h}" rx="10" fill="{PANEL}" stroke="{BORDER}"/>
  <text x="{x + 16}" y="{panel_top + 24}" font-family="{FONT}" font-size="13.5" font-weight="600" fill="{TEXT}">{esc(title)}</text>'''

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-labelledby="title desc">
  <title id="title">OpenStack contribution statistics for {esc(name)}</title>
  <desc id="desc">Stackalytics {esc(METRIC_LABEL.lower())}: timeline and projects.</desc>

  <defs>
    <linearGradient id="accentH" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="{ACCENT}"/>
      <stop offset="1" stop-color="{ACCENT2}"/>
    </linearGradient>
    <linearGradient id="accentV" x1="0" y1="1" x2="0" y2="0">
      <stop offset="0" stop-color="{ACCENT}"/>
      <stop offset="1" stop-color="{ACCENT2}"/>
    </linearGradient>
  </defs>

  <rect x="0" y="0" width="{W}" height="{H}" rx="12" fill="{PAGE}"/>
  <rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="12" fill="{SURFACE}" stroke="{BORDER}" stroke-width="1"/>

  <!-- Header -->
  <text x="{pad}" y="44" font-family="{FONT}" font-size="22" font-weight="700" fill="{TEXT}">{esc(name)}</text>
  <text x="{pad}" y="68" font-family="{FONT}" font-size="13" fill="{MUTED}">@{esc(USER_ID)} · OpenStack contributions via Stackalytics</text>

  <!-- Summary chips (no companies) -->
  <g font-family="{FONT}">
    <rect x="{W - pad - 250}" y="30" width="120" height="44" rx="10" fill="{PANEL}" stroke="{BORDER}"/>
    <text x="{W - pad - 190}" y="50" text-anchor="middle" font-size="18" font-weight="700" fill="{TEXT}">{fmt(total)}</text>
    <text x="{W - pad - 190}" y="66" text-anchor="middle" font-size="10.5" fill="{MUTED}">{esc(METRIC_LABEL.upper())}</text>

    <rect x="{W - pad - 120}" y="30" width="120" height="44" rx="10" fill="{PANEL}" stroke="{BORDER}"/>
    <text x="{W - pad - 60}" y="50" text-anchor="middle" font-size="18" font-weight="700" fill="{TEXT}">{len(breakdown)}</text>
    <text x="{W - pad - 60}" y="66" text-anchor="middle" font-size="10.5" fill="{MUTED}">PROJECTS</text>
  </g>

  <line x1="{pad}" y1="{header_h}" x2="{W - pad}" y2="{header_h}" stroke="{BORDER}"/>

  <!-- Panels -->{panel(left_x, "Patch sets over time" if METRIC == "patchsets" else f"{METRIC_LABEL} over time")}
  {''.join(bars)}
  {''.join(axis)}
{panel(right_x, "Projects")}{''.join(rows)}

  <!-- Footer -->
  <text x="{pad}" y="{H - 16}" font-family="{FONT}" font-size="11" fill="{MUTED}">{esc(scope)} · Data: Stackalytics (opensteak) · auto-updated</text>
  <a href="{esc(stats_url)}" target="_blank">
    <text x="{W - pad}" y="{H - 16}" text-anchor="end" font-family="{FONT}" font-size="11.5" font-weight="600" fill="{ACCENT}">View full stats &#8599;</text>
  </a>
</svg>
'''
    OUT.write_text(svg, encoding="utf-8")
    pretty = ", ".join(f"{n}={fmt(v)}" for n, v in breakdown)
    print(f"Generated {OUT}: {esc(name)} | total={fmt(total)} | {pretty}")


if __name__ == "__main__":
    main()
