import unittest

from log_report import aggregate, parse_logs


class HealthReportTests(unittest.TestCase):
    def test_latency_and_server_errors_are_counted_independently(self):
        events = [("/items", 200, i) for i in range(1, 20)]
        events += [("/items", 503, 3)]
        metrics = aggregate(events, 10)["overall"]
        self.assertEqual(metrics["p95_ms"], 18)
        self.assertEqual(metrics["error_rate_pct"], 5)
        self.assertEqual(metrics["within_objective_pct"], 50)

    def test_bad_row_points_to_input_line(self):
        with self.assertRaisesRegex(ValueError, "line 2"):
            list(parse_logs(["\n", '{"route":"/items","status":200,"duration_ms":NaN}']))
