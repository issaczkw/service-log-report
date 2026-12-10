"""Turn structured HTTP logs into a service health report."""

import argparse
import json
import math
import sys
from collections import defaultdict
from pathlib import Path


def parse_logs(lines):
    for line_number, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
            route, status, latency = row["route"], row["status"], row["duration_ms"]
            if not isinstance(route, str) or not route.startswith("/"):
                raise ValueError("route must be a path template")
            if type(status) is not int or not 100 <= status <= 599:
                raise ValueError("status must be an HTTP status code")
            if type(latency) not in (int, float) or not 0 <= latency <= 86_400_000:
                raise ValueError("duration_ms must be finite and between zero and one day")
        except (ValueError, TypeError, KeyError) as error:
            raise ValueError(f"line {line_number}: {error}") from error
        yield route, status, latency


def aggregate(logs, objective_ms):
    routes = defaultdict(list)
    overall = []
    for route, status, latency in logs:
        event = (status, latency)
        overall.append(event)
        routes[route].append(event)

    def metrics(events):
        count = len(events)
        errors = sum(status >= 500 for status, _ in events)
        good = sum(status < 500 and latency <= objective_ms for status, latency in events)
        latencies = sorted(latency for _, latency in events)
        return {
            "requests": count,
            "server_errors": errors,
            "error_rate_pct": round(errors / count * 100, 2) if count else None,
            "p95_ms": latencies[math.ceil(0.95 * count) - 1] if count else None,
            "within_objective_pct": round(good / count * 100, 2) if count else None,
        }

    summary = [{"route": route, **metrics(events)} for route, events in routes.items()]
    summary.sort(key=lambda row: (-row["server_errors"], -row["p95_ms"], row["route"]))
    return {"objective_ms": objective_ms, "overall": metrics(overall), "routes": summary}


def to_markdown(report):
    lines = [
        "# Service health report",
        "",
        f"Latency objective: {report['objective_ms']:g} ms",
        "",
        "| Route | Requests | 5xx | Error rate | p95 (ms) | Within objective |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in [{"route": "Overall", **report["overall"]}, *report["routes"]]:
        route = row["route"].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        route = route.replace("|", "&#124;").replace("\n", " ").replace("\r", " ").replace("`", "&#96;")
        error_rate = "—" if row["error_rate_pct"] is None else f"{row['error_rate_pct']:.2f}%"
        p95 = "—" if row["p95_ms"] is None else f"{row['p95_ms']:g}"
        objective = "—" if row["within_objective_pct"] is None else f"{row['within_objective_pct']:.2f}%"
        lines.append(f"| {route} | {row['requests']} | {row['server_errors']} | {error_rate} | {p95} | {objective} |")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    parser.add_argument("--objective-ms", type=float, default=250)
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    args = parser.parse_args()
    if not math.isfinite(args.objective_ms) or args.objective_ms <= 0:
        parser.error("--objective-ms must be positive and finite")
    try:
        with args.log.open(encoding="utf-8") as source:
            report = aggregate(parse_logs(source), args.objective_ms)
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2) if args.format == "json" else to_markdown(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
