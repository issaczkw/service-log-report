# Service Log Report

Turn JSON Lines HTTP logs into a route-by-route health report. See request volume, server errors, p95 latency, and the share of requests within a latency objective. The Markdown output can go straight into an incident review.

## Try it

Requires Python 3.10+. The included logs are synthetic.

```sh
python3 log_report.py sample.jsonl
python3 log_report.py sample.jsonl --objective-ms 200 --format json
python3 -m unittest -v
```

The sample uses a 250 ms objective. The report surfaces `/checkout` first because it has the most server errors.

| Route | Requests | 5xx | p95 | Within objective |
| --- | ---: | ---: | ---: | ---: |
| Overall | 8 | 1 | 702 ms | 75% |
| /checkout | 4 | 1 | 702 ms | 50% |
| /items/{id} | 2 | 0 | 88 ms | 100% |

Each input line is an object containing `route`, `status`, and `duration_ms`. Send route templates such as `/items/{id}` to keep parameterized routes together. The program reports malformed records with their line number.

The p95 uses the nearest-rank method. A request meets the objective when its status is below 500 and its duration is at or below the threshold. Exact percentiles keep latency values in memory.
