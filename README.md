# Python Uptime Monitor

A lightweight TCP and HTTP/HTTPS uptime monitoring tool built purely with the Python standard library (zero external dependencies).

## Features
- **External configuration (`targets.json`):** Add, edit, or disable targets (`"enabled": true/false`) without modifying Python code.
- **TCP port checks (`socket`):** Verifies raw TCP 3-way handshakes for services like DNS (`53`) and SSH (`22`), classifying timeouts, refused connections, and DNS resolution failures separately.
- **HTTP/HTTPS health checks (`urllib`):** Confirms real web response status codes so broken endpoints (e.g., `404`/`500`) are flagged `DOWN` even when port `443` is open.
- **CSV history logging (`logs/uptime.csv`):** Appends timestamped check results with blank latency values for failed checks so spreadsheet averages stay accurate.
- **Uptime summary report (`summary.py`):** Reads `logs/uptime.csv` and prints total checks, uptime percentage, average latency, and latest status/detail per service.
- **Flexible scheduling:** Run once (for Windows Task Scheduler / cron) or continuously with `--interval <seconds>`.
- **Stateful alerting (`state.json` + `logs/incidents.log`):** Tracks each target's previous state and logs alerts only on `UP -> DOWN` or `DOWN -> UP` transitions to avoid alert fatigue.

## Project Structure
```text
uptime-monitor/
├── monitor.py      # Runs TCP/HTTP checks, logs CSV data, and records state-change alerts
├── summary.py      # Generates an uptime and average latency report from logs/uptime.csv
├── targets.json    # Target definitions (TCP hosts/ports and HTTP/HTTPS URLs)
├── logs/           # Auto-created at runtime (uptime.csv, incidents.log) — gitignored
└── state.json      # Auto-created at runtime to track last known status — gitignored