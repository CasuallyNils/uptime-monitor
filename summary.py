import csv
from collections import defaultdict
from pathlib import Path

# Anchor path to the folder where summary.py lives
BASE_DIR = Path(__file__).resolve().parent
LOG_FILE = BASE_DIR / "logs" / "uptime.csv"


def build_summary(log_path=LOG_FILE):
    if not log_path.exists():
        print(f"No log file found at {log_path}. Run monitor.py first.")
        return

    # Auto-create a fresh stats dictionary the first time each service name appears
    stats = defaultdict(
        lambda: {
            "total": 0,
            "up": 0,
            "latencies": [],
            "last_status": "",
            "last_detail": "",
        }
    )

    with open(log_path, "r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            name = row["name"]
            entry = stats[name]
            entry["total"] += 1
            if row["status"] == "UP":
                entry["up"] += 1

            # Skip blank latency cells from failed checks (e.g., timeouts)
            raw_latency = row["latency_ms"].strip()
            if raw_latency:
                entry["latencies"].append(float(raw_latency))

            entry["last_status"] = row["status"]
            entry["last_detail"] = row["detail"]

    if not stats:
        print("Log file is empty. Run monitor.py to record checks.")
        return

    print("\n=== Uptime Summary Report ===")
    print(f"Source: {log_path}\n")
    print(
        f"{'Service':<18} | {'Checks':>6} | {'Uptime':>7} | {'Avg ms':>8} | {'Last Status':<11} | Last Detail"
    )
    print("-" * 86)

    for name, entry in stats.items():
        total = entry["total"]
        uptime_pct = (entry["up"] / total) * 100
        latencies = entry["latencies"]
        avg_text = f"{sum(latencies) / len(latencies):.1f}" if latencies else "-"
        print(
            f"{name:<18} | {total:>6} | {uptime_pct:>6.1f}% | {avg_text:>8} | "
            f"{entry['last_status']:<11} | {entry['last_detail']}"
        )



if __name__ == "__main__":
    build_summary()