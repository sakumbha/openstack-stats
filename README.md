# OpenStack Contribution Card

A small SVG card for a GitHub profile README, generated from Stackalytics.

## Add to your profile README

After pushing this repository to GitHub, add:

```html
<p align="center">
  <a href="https://stackalytics.opensteak.fr/?metric=patchsets&person=a%3A38762">
    <img src="https://raw.githubusercontent.com/sakumbha/openstack-stats/main/card.svg" alt="OpenStack contribution statistics for sakumbha" width="980">
  </a>
</p>
```

Replace `openstack-stats` if you choose a different repository name.

## How it works

- `generate_card.py` reads contribution data from the opensteak-hosted
  Stackalytics rewrite at <https://stackalytics.opensteak.fr>.
  The old `stackalytics.io` host is offline, and this rewrite no longer
  exposes the `/api/1.0` JSON API, so the script parses the JSON embedded in
  each page's `<script id="chart-data">` element instead.
- It calculates the total number of patch sets and the Glance/Manila portions.
- `.github/workflows/update-card.yml` regenerates the SVG weekly and commits it.
- `workflow_dispatch` lets you refresh it manually.

## Configuration (environment variables)

| Variable | Default | Purpose |
| --- | --- | --- |
| `STACKALYTICS_BASE` | `https://stackalytics.opensteak.fr` | Data source host |
| `STACKALYTICS_PERSON` | `a:38762` | Internal person id used by the instance |
| `STACKALYTICS_USER` | `sakumbha` | Display label on the card |
| `STACKALYTICS_METRIC` | `patchsets` | One of: `commits`, `loc`, `reviews`, `core_reviews`, `approvals`, `patchsets` |
| `STACKALYTICS_RELEASES` | *(empty = all-time)* | Comma-separated release labels. Leave empty to report all-time; the full release list is auto-discovered, so new releases are picked up automatically and you never need to update it. |

> Tip: find your person id by opening your profile on
> <https://stackalytics.opensteak.fr>; the URL contains `person=a:<number>`.
