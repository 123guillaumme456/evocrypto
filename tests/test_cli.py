import json
import tempfile
import unittest
from pathlib import Path

from evocrypto.cli import main


class CliTests(unittest.TestCase):
    def test_analyze_writes_json_report(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            prices = root / "prices.csv"
            prices.write_text(
                "timestamp,symbol,close\n"
                + "".join(
                    f"2024-01-01T{hour:02d}:00:00Z,BTC,{100 + hour * 10}\n"
                    for hour in range(9)
                ),
                encoding="utf-8",
            )
            news = root / "articles.jsonl"
            news.write_text(
                "".join(
                    json.dumps(
                        {
                            "timestamp": f"2024-01-01T{hour:02d}:30:00Z",
                            "title": "Hack Bitcoin" if hour % 2 == 0 else "ETF Bitcoin",
                            "symbols": ["BTC"],
                        }
                    )
                    + "\n"
                    for hour in range(5)
                ),
                encoding="utf-8",
            )
            output = root / "report.json"
            result = main(
                [
                    "analyze",
                    "--prices",
                    str(prices),
                    "--news",
                    str(news),
                    "--horizon-hours",
                    "1",
                    "--min-count",
                    "1",
                    "--output",
                    str(output),
                ]
            )
            self.assertEqual(result, 0)
            report = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(report["parameters"]["horizon_hours"], 1)
            self.assertEqual(report["parameters"]["price_time"], "close")
            self.assertEqual(report["symbols"][0]["symbol"], "BTC")
            self.assertEqual(report["symbols"][0]["observations"], 5)


if __name__ == "__main__":
    unittest.main()
