# IIS-Pulse_Dashboard

<img width="1344" height="756" alt="demopulse" src="https://github.com/user-attachments/assets/bd399555-a6e3-4c1b-916f-dab4e31792a4" />


A lightweight Flask web dashboard (`miniaccess_allsites.py`) for summarizing and viewing site/service access metrics from log data, with optional friendly site-name mapping via `sitemap.json` or `site_map.json`.

## Requirements

* Python 3
* Flask (`pip install flask`)

## Optional Site Map

Place a `sitemap.json` (or `site_map.json`) file in the same directory as `miniaccess_allsites.py` to map service IDs (`svcid`) to readable names:

```json
{
  "W3SVC1": "Main Site",
  "W3SVC2": "API Endpoint"
}
