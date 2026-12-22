import argparse
import csv
import json
import socket
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse



# Anchor file paths to the folder where monitor.py lives
BASE_DIR = Path(__file__).resolve().parent
TARGETS_FILE = BASE_DIR / "targets.json"
LOG_FILE = BASE_DIR / "logs" / "uptime.csv"
TIMEOUT_SECONDS = 3
STATE_FILE = BASE_DIR / "state.json"
INCIDENT_LOG = BASE_DIR / "logs" / "incidents.log"

CSV_HEADERS = ["timestamp", "name", "host", "port", "status", "latency_ms", "detail"]



#Load targets.json 
def load_targets(file_path=TARGETS_FILE):
    with open(file_path, "r", encoding="utf-8") as f:
        return json.load(f)



#To attach one check result row to the local CSV log file (uptime.csv)
def log_result(row, log_path=LOG_FILE):
    log_path.parent.mkdir(parents=True, exist_ok=True)
    write_header = not log_path.exists() or log_path.stat().st_size == 0

    with open(log_path, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if write_header:
            writer.writerow(CSV_HEADERS)
        writer.writerow(row)



# Load each service's previous UP/DOWN status (returns {} on first run)
def load_state(state_path=STATE_FILE):
    if not state_path.exists():
        return {}
    try:
        with open(state_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, OSError):
        return {}


# Save current UP/DOWN statuses to state.json for the next run
def save_state(state, state_path=STATE_FILE):
    with open(state_path, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)


# Print and log an alert only when a service transitions UP <-> DOWN
def record_incident(
    timestamp, name, old_status, new_status, detail, incident_path=INCIDENT_LOG
):
    incident_path.parent.mkdir(parents=True, exist_ok=True)
    event = "ALERT: DOWN" if new_status == "DOWN" else "RECOVERED: UP"
    line = f"[{timestamp}] [{event}] {name}: {old_status} -> {new_status} ({detail})"
    print(f"    >>> {line}")
    with open(incident_path, "a", encoding="utf-8") as f:
        f.write(line + "\n")



#Port Checker
def check_port(host, port, timeout=TIMEOUT_SECONDS):
    #Starting the stop watch
    start = time.perf_counter() 
    try:
        with socket.create_connection((host, port), timeout=timeout): #Resolves hostname/ and attempt TCP 3-way handshake
            latency_ms = round((time.perf_counter() - start) * 1000, 1)
            return True, latency_ms, "OK" #If it succeeds
    except socket.timeout:
        return False, None, "Timeout" #No response after 3 seconds /firewall dropping packets /offline device/ wrong IP
    except ConnectionRefusedError:
        return False, None, "Port closed / refused" #Machine is online and replied to TCP reset/ nothing is listening on the port
    except socket.gaierror:
        return False, None, "DNS lookup failed" #DNS failed to translate a domainds name into an IP address.
    except OSError as exc:
        return False, None, str(exc) #Catch all safety net for other OS level issues 



# HTTP/HTTPS Checker (verifies web response)
def check_http(url, timeout=TIMEOUT_SECONDS):
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "UptimeMonitor/1.0"},
    )
    start = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            latency_ms = round((time.perf_counter() - start) * 1000, 1)
            reason = response.reason or "OK"
            return True, latency_ms, f"HTTP {response.status} {reason}"
    except urllib.error.HTTPError as exc:
        latency_ms = round((time.perf_counter() - start) * 1000, 1)
        detail = f"HTTP {exc.code} {exc.reason}"
        exc.close()
        return False, latency_ms, detail
    except urllib.error.URLError as exc:
        reason = exc.reason
        if isinstance(reason, socket.timeout):
            return False, None, "Timeout"
        if isinstance(reason, socket.gaierror):
            return False, None, "DNS lookup failed"
        if isinstance(reason, ConnectionRefusedError):
            return False, None, "Port closed / refused"
        return False, None, str(reason)
    except socket.timeout:
        return False, None, "Timeout"
    except OSError as exc:
        return False, None, str(exc)



def run_checks():
    targets = load_targets()
    state = load_state()  # Load previous statuses
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"\n[{timestamp}] Running uptime checks...")

    for target in targets:
        if not target.get("enabled", True):
            continue

        name = target["name"]
        check_type = target.get("type", "tcp").lower()

        if check_type == "http":
            url = target["url"]
            parsed = urlparse(url)
            host = parsed.hostname or url
            port = parsed.port or (443 if parsed.scheme == "https" else 80)
            is_up, latency_ms, detail = check_http(url)
        else:
            host = target["host"]
            port = target["port"]
            is_up, latency_ms, detail = check_port(host, port)

        status = "UP" if is_up else "DOWN"
        latency_text = f"{latency_ms} ms" if latency_ms is not None else "-"

        print(
            f"  [{status:<4}] {name:<18} ({host}:{port}) | {latency_text:<8} | {detail}"
        )

        # Alert only on state changes (first run seeds state without alerting)
        prev_status = state.get(name)
        if prev_status is not None and prev_status != status:
            record_incident(timestamp, name, prev_status, status, detail)
        state[name] = status

        # Leave failed latency blank so spreadsheets can average the column cleanly
        csv_latency = "" if latency_ms is None else latency_ms
        log_result([timestamp, name, host, port, status, csv_latency, detail])

    save_state(state)  # Write updated statuses once the round finishes



# Parse optional command-line flags (e.g., --interval 60)
def parse_args():
    parser = argparse.ArgumentParser(
        description="Check TCP ports and HTTP/HTTPS endpoints and log results to CSV."
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=None,
        help="Repeat checks every N seconds until you press Ctrl+C.",
    )
    return parser.parse_args()


def main():
    args = parse_args()

    # No --interval flag: run once and exit (ideal for Windows Task Scheduler)
    if args.interval is None:
        run_checks()
        return

    if args.interval <= 0:
        raise SystemExit("Error: --interval must be a positive integer (seconds).")

    print(f"Starting continuous monitoring every {args.interval}s. Press Ctrl+C to stop.")
    try:
        while True:
            run_checks()
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\nMonitoring stopped by user.")

if __name__ == "__main__": #incase I write another file and write "from monitor import check_port", python will know monitor.py is being imported and not ran directly
    main()