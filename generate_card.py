#!/usr/bin/env python3
"""Generate an OpenStack contribution SVG card from Stackalytics.

The historical stackalytics.io host is offline, so this script targets the
opensteak-hosted rewrite (https://stackalytics.opensteak.fr). That instance
no longer exposes the /api/1.0 JSON API; instead every page embeds its chart
data as JSON inside a <script id="chart-data"> element, which we parse.
"""
import html
import json
import os
import re
import urllib.parse
import urllib.request
from pathlib import Path

# Data source (opensteak Stackalytics rewrite).
BASE = os.getenv("STACKALYTICS_BASE", "https://stackalytics.opensteak.fr")

# Who to report on. The opensteak instance identifies people by an internal id
# ("a:<number>"), e.g. a:38762. STACKALYTICS_USER is only the display label.
PERSON = os.getenv("STACKALYTICS_PERSON", "a:38762")
USER_ID = os.getenv("STACKALYTICS_USER", "sakumbha")

# Metric to chart. Valid values on this instance: commits, loc, reviews,
# core_reviews, approvals, patchsets. (person-day no longer exists.)
METRIC = os.getenv("STACKALYTICS_METRIC", "patchsets")

# Releases to include (comma-separated). Must match the instance's labels.
RELEASES = [
    r.strip()
    for r in os.getenv(
        "STACKALYTICS_RELEASES",
        "2027.1 Indri,2026.2 Hibiscus,2026.1 Gazpacho",
    ).split(",")
    if r.strip()
]

# Projects to break out on the card, mapped to their full repository names.
PROJECTS = {
    "glance": "openstack/glance",
    "manila": "openstack/manila",
}

OUT = Path("card.svg")

_CHART_DATA_RE = re.compile(
    r'<script[^>]*id="chart-data"[^>]*>(.*?)</script>', re.DOTALL
)


def fetch_chart_data(project=None):
    """Fetch a page and return the embedded #chart-data JSON as a dict."""
    params = [("metric", METRIC), ("person", PERSON)]
    for release in RELEASES:
        params.append(("release", release))
    if project:
        params.append(("project", project))

    url = f"{BASE}/?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(
        url, headers={"User-Agent": "openstack-stats-card/2.0"}
    )
    with urllib.request.urlopen(req, timeout=30) as response:
        page = response.read().decode("utf-8", "replace")

    match = _CHART_DATA_RE.search(page)
    if not match:
        raise RuntimeError(f"No chart-data found at {url}")
    return json.loads(match.group(1))


def total_from(data):
    """Sum the weekly timeline buckets into a single total."""
    return sum(float(p.get("value", 0)) for p in data.get("timeline", []))


def esc(value):
    return html.escape(str(value), quote=True)


def fmt(value):
    try:
        n = float(value)
        if n.is_integer():
            return str(int(n))
        return f"{n:.1f}"
    except Exception:
        return "0"


def main():
    total = total_from(fetch_chart_data())

    values = {}
    for label, repo in PROJECTS.items():
        values[label] = total_from(fetch_chart_data(project=repo))

    glance = values.get("glance", 0.0)
    manila = values.get("manila", 0.0)
    other = max(total - (glance + manila), 0.0)

    if total <= 0:
        glance_pct = manila_pct = 0
    else:
        glance_pct = round(glance / total * 100)
        manila_pct = round(manila / total * 100)

    # Card dimensions are intentionally compact for a GitHub profile README.
    W, H = 980, 300
    bar_max = 420
    glance_w = int(bar_max * (glance / max(max(glance, manila), 1)))
    manila_w = int(bar_max * (manila / max(max(glance, manila), 1)))

    # Build the link so a click lands on the exact filtered view: metric,
    # each release, then the (empty) namespace/project/company fields and the
    # person id -- matching the Stackalytics UI's own query string order.
    stats_params = [("metric", METRIC)]
    for release in RELEASES:
        stats_params.append(("release", release))
    stats_params += [
        ("namespace", ""),
        ("project", ""),
        ("company", ""),
        ("person", PERSON),
    ]
    stats_url = f"{BASE}/?{urllib.parse.urlencode(stats_params)}"

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-labelledby="title desc">
  <title id="title">OpenStack contribution statistics for {esc(USER_ID)}</title>
  <desc id="desc">Stackalytics patch-set contribution statistics, including Glance and Manila.</desc>
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#0d1117"/>
      <stop offset="1" stop-color="#111827"/>
    </linearGradient>
    <linearGradient id="blue" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="#2f81f7"/>
      <stop offset="1" stop-color="#58a6ff"/>
    </linearGradient>
    <linearGradient id="green" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="#2ea043"/>
      <stop offset="1" stop-color="#56d364"/>
    </linearGradient>
  </defs>
  <rect x="1" y="1" width="978" height="298" rx="18" fill="url(#bg)" stroke="#30363d" stroke-width="2"/>

  <!-- Header -->
  <rect x="28" y="28" width="58" height="58" rx="14" fill="#fff"/>
  <text x="57" y="64" text-anchor="middle" font-family="Arial,Helvetica,sans-serif" font-size="28" font-weight="700" fill="#da2b4d">S</text>
  <text x="104" y="52" font-family="Arial,Helvetica,sans-serif" font-size="23" font-weight="700" fill="#f0f6fc">OpenStack Contributor</text>
  <text x="104" y="77" font-family="Arial,Helvetica,sans-serif" font-size="15" fill="#8b949e">Stackalytics · {esc(USER_ID)}</text>
  <rect x="816" y="35" width="126" height="34" rx="17" fill="#0d3b20" stroke="#238636"/>
  <text x="879" y="58" text-anchor="middle" font-family="Arial,Helvetica,sans-serif" font-size="14" font-weight="700" fill="#56d364">↗ Upstream</text>

  <!-- Left metric -->
  <text x="32" y="135" font-family="Arial,Helvetica,sans-serif" font-size="14" fill="#8b949e">TOTAL PATCH SETS</text>
  <text x="32" y="188" font-family="Arial,Helvetica,sans-serif" font-size="52" font-weight="700" fill="#f0f6fc">{fmt(total)}</text>
  <text x="34" y="214" font-family="Arial,Helvetica,sans-serif" font-size="14" fill="#8b949e">OpenStack contribution activity</text>
  <text x="34" y="255" font-family="Arial,Helvetica,sans-serif" font-size="14" font-weight="600" fill="#c9d1d9">Glance → Manila</text>

  <line x1="300" y1="106" x2="300" y2="268" stroke="#30363d"/>

  <!-- Projects -->
  <text x="330" y="135" font-family="Arial,Helvetica,sans-serif" font-size="14" fill="#8b949e">CONTRIBUTIONS BY PROJECT</text>

  <text x="330" y="169" font-family="Arial,Helvetica,sans-serif" font-size="16" font-weight="700" fill="#f0f6fc">Glance</text>
  <text x="900" y="169" text-anchor="end" font-family="Arial,Helvetica,sans-serif" font-size="16" font-weight="700" fill="#f0f6fc">{fmt(glance)}</text>
  <rect x="330" y="181" width="570" height="12" rx="6" fill="#21262d"/>
  <rect x="330" y="181" width="{glance_w}" height="12" rx="6" fill="url(#blue)"/>
  <text x="914" y="191" font-family="Arial,Helvetica,sans-serif" font-size="12" fill="#8b949e">{glance_pct}%</text>

  <text x="330" y="226" font-family="Arial,Helvetica,sans-serif" font-size="16" font-weight="700" fill="#f0f6fc">Manila</text>
  <text x="900" y="226" text-anchor="end" font-family="Arial,Helvetica,sans-serif" font-size="16" font-weight="700" fill="#f0f6fc">{fmt(manila)}</text>
  <rect x="330" y="238" width="570" height="12" rx="6" fill="#21262d"/>
  <rect x="330" y="238" width="{manila_w}" height="12" rx="6" fill="url(#green)"/>
  <text x="914" y="248" font-family="Arial,Helvetica,sans-serif" font-size="12" fill="#8b949e">{manila_pct}%</text>

  <a href="{esc(stats_url)}">
    <rect x="690" y="262" width="250" height="28" rx="14" fill="none" stroke="#484f58"/>
    <text x="815" y="281" text-anchor="middle" font-family="Arial,Helvetica,sans-serif" font-size="13" font-weight="600" fill="#c9d1d9">View full Stackalytics stats ↗</text>
  </a>

  <!-- Tiny note -->
  <text x="32" y="285" font-family="Arial,Helvetica,sans-serif" font-size="10" fill="#6e7681">Data: Stackalytics (opensteak) · updated by GitHub Actions</text>
</svg>
'''
    OUT.write_text(svg, encoding="utf-8")
    print(
        f"Generated {OUT}: total={total:.2f}, glance={glance:.2f}, "
        f"manila={manila:.2f}, other={other:.2f}"
    )


if __name__ == "__main__":
    main()
