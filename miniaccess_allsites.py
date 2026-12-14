#!/usr/bin/env python3
from collections import Counter
import json
import os
import re
from flask import Flask, render_template_string

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SITEMAP_CANDIDATES = [
    os.path.join(BASE_DIR, "sitemap.json"),
    os.path.join(BASE_DIR, "site_map.json"),
]


# ---------- Load site map ----------
def load_site_map() -> dict[str, str]:
    for path in SITEMAP_CANDIDATES:
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8-sig") as f:
                    data = json.load(f)
                    if isinstance(data, dict):
                        return {str(k): str(v) for k, v in data.items()}
            except Exception as e:
                print(f"[!] Failed to load sitemap from {path}: {e}")
    return {}


def get_site_name(svcid: str, site_map: dict[str, str]) -> str:
    return site_map.get(svcid, svcid)


# ---------- IIS log parsing ----------
log_root = os.path.expandvars(r"%SystemDrive%\inetpub\logs\LogFiles")

# Enhanced Regex to ensure we capture time_taken reliably
log_pattern = re.compile(
    r"^(?P<date>\S+) (?P<time>\S+) (?P<s_ip>\S+) "
    r"(?P<cs_method>\S+) (?P<cs_uri_stem>\S+) (?P<cs_uri_query>\S+) "
    r"(?P<s_port>\S+) (?P<cs_username>\S+) (?P<c_ip>\S+) "
    r"(?P<cs_user_agent>\S+) (?P<cs_referer>\S+) "
    r"(?P<sc_status>\d+) (?P<sc_substatus>\d+) "
    r"(?P<sc_win32_status>\d+) (?P<time_taken>\d+)"
)


def parse_logs(site_map: dict[str, str]):
    site_stats = {}
    global_counts = Counter()

    if not os.path.exists(log_root):
        return {"error": "Log path not found"}, {}

    for site_folder in sorted(os.listdir(log_root)):
        site_path = os.path.join(log_root, site_folder)
        if not os.path.isdir(site_path):
            continue

        site_name = get_site_name(site_folder, site_map)
        if site_name not in site_stats:
            site_stats[site_name] = {
                "requests": 0,
                "status": Counter(),
                "methods": Counter(),
                "latency_sum": 0,
                "avg_latency": 0,
            }

        # Only look at the 2 most recent logs to keep the dashboard fast
        log_files = sorted(
            [f for f in os.listdir(site_path) if f.endswith(".log")],
            reverse=True,
        )[:2]

        for logfile in log_files:
            try:
                with open(os.path.join(site_path, logfile), "r", encoding="utf-8", errors="ignore") as f:
                    for line in f:
                        if line.startswith("#"):
                            continue
                        m = log_pattern.match(line.strip())
                        if not m:
                            continue

                        data = m.groupdict()
                        status = data["sc_status"]
                        method = data["cs_method"]
                        latency = int(data["time_taken"])

                        site_stats[site_name]["requests"] += 1
                        site_stats[site_name]["status"][status] += 1
                        site_stats[site_name]["methods"][method] += 1
                        site_stats[site_name]["latency_sum"] += latency

                        global_counts["requests"] += 1
                        global_counts[f"status_{status}"] += 1
            except Exception:
                continue

        if site_stats[site_name]["requests"] > 0:
            site_stats[site_name]["avg_latency"] = round(
                site_stats[site_name]["latency_sum"] / site_stats[site_name]["requests"],
                2,
            )

    return global_counts, site_stats


# ---------- Modern HTML Template ----------
TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>IIS Pulse | Dashboard</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <style>
        body { background-color: #0f172a; color: #f8fafc; }
        .card { background-color: #1e293b; border: 1px solid #334155; border-radius: 0.75rem; padding: 1.5rem; }
    </style>
</head>
<body class="p-6">
    <div class="max-w-7xl mx-auto">
        <header class="flex justify-between items-center mb-8">
            <h1 class="text-3xl font-bold text-blue-400">🌐 IIS Pulse <span class="text-slate-500 font-light">Dashboard</span></h1>
            <div class="text-right">
                <p class="text-sm text-slate-400">Total Global Requests</p>
                <p class="text-2xl font-mono text-white">{{ global_stats['requests'] }}</p>
            </div>
        </header>

        <div class="grid grid-cols-1 lg:grid-cols-3 gap-6 mb-8">
            <div class="card lg:col-span-1">
                <h2 class="text-lg font-semibold mb-4 text-slate-300">Request Distribution</h2>
                <canvas id="siteChart"></canvas>
            </div>
            <div class="card lg:col-span-2">
                <h2 class="text-lg font-semibold mb-4 text-slate-300">Performance Summary</h2>
                <div class="grid grid-cols-2 md:grid-cols-4 gap-4">
                    {% for site, stats in site_stats.items() %}
                    <div class="bg-slate-800 p-4 rounded-lg">
                        <p class="text-xs text-slate-400 truncate">{{ site }}</p>
                        <p class="text-xl font-bold">{{ stats['requests'] }} <span class="text-xs font-normal text-slate-500">reqs</span></p>
                        <p class="text-sm text-blue-400">{{ stats['avg_latency'] }}ms <span class="text-xs text-slate-500">avg</span></p>
                    </div>
                    {% endfor %}
                </div>
            </div>
        </div>

        <h2 class="text-2xl font-bold mb-6 text-slate-300">Site Deep Dive</h2>
        <div class="grid grid-cols-1 md:grid-cols-2 gap-6">
            {% for site, stats in site_stats.items() %}
            <div class="card">
                <div class="flex justify-between items-start mb-4">
                    <h3 class="text-xl font-bold text-white">{{ site }}</h3>
                    <span class="px-2 py-1 bg-blue-900 text-blue-200 text-xs rounded uppercase">Active</span>
                </div>

                <div class="space-y-4">
                    <div>
                        <div class="flex justify-between text-sm mb-1">
                            <span>Status Success (2xx)</span>
                            <span class="text-green-400">{{ stats['status']['200'] + stats['status']['204'] + stats['status']['304'] }}</span>
                        </div>
                        <div class="w-full bg-slate-700 h-2 rounded-full overflow-hidden">
                            <div class="bg-green-500 h-full" style="width: 85%"></div>
                        </div>
                    </div>

                    <div class="grid grid-cols-2 gap-4 pt-2">
                        <div class="text-sm">
                            <p class="text-slate-400">Top Method</p>
                            <p class="font-mono text-yellow-400 uppercase">{{ stats['methods'].most_common(1)[0][0] if stats['methods'] else 'N/A' }}</p>
                        </div>
                        <div class="text-sm text-right">
                            <p class="text-slate-400">Total Errors</p>
                            <p class="font-mono text-red-400">
                                {{ stats['status']['404'] + stats['status']['500'] }}
                            </p>
                        </div>
                    </div>
                </div>
            </div>
            {% endfor %}
        </div>
    </div>

    <script>
        const siteLabels = [{% for site in site_stats.keys() %}"{{ site }}",{% endfor %}];
        const siteData = [{% for stats in site_stats.values() %}{{ stats['requests'] }},{% endfor %}];

        const ctx = document.getElementById('siteChart').getContext('2d');
        new Chart(ctx, {
            type: 'doughnut',
            data: {
                labels: siteLabels,
                datasets: [{
                    data: siteData,
                    backgroundColor: ['#3b82f6', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6'],
                    borderWidth: 0
                }]
            },
            options: {
                plugins: { legend: { position: 'bottom', labels: { color: '#94a3b8' } } }
            }
        });
    </script>
</body>
</html>
"""

app = Flask(__name__)


@app.route("/")
def dashboard():
    site_map = load_site_map()
    global_stats, site_stats = parse_logs(site_map)
    return render_template_string(TEMPLATE, global_stats=global_stats, site_stats=site_stats)


if __name__ == "__main__":
    # Note: Ensure you run as Administrator to access C:\inetpub\logs
    app.run(host="0.0.0.0", port=5000, debug=True)
