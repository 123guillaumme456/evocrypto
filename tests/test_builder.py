import csv
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from evocrypto.builder import build_articles_csv, build_prices_csv, parse_feed
from evocrypto.cli import main

RAW_PRICES = """Date,Open,High,Low,Close,Volume
2024-01-01 00:00:00,100,101,99,100,10
2024-01-01 01:00:00,110,111,109,110,10
"""

RSS_FEED = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>Actualités crypto</title>
    <item>
      <title>Hack Bitcoin</title>
      <link>https://example.test/article-1</link>
      <pubDate>Mon, 01 Jan 2024 00:30:00 GMT</pubDate>
    </item>
    <item>
      <title>ETF Ethereum</title>
      <link>https://example.test/article-2</link>
      <pubDate>2024-01-01T01:30:00Z</pubDate>
    </item>
  </channel>
</rss>
"""


class BuilderTests(unittest.TestCase):
    def test_build_prices_csv_normalizes_cryptodatadownload(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            raw = root / "binance_BTCUSDT_1h.csv"
            raw.write_text(RAW_PRICES, encoding="utf-8")
            output = root / "nested" / "prices.csv"
            count = build_prices_csv([raw], [], output, price_time="start")
            self.assertEqual(count, 2)
            with output.open(encoding="utf-8", newline="") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(rows[0]["timestamp"], "2024-01-01T01:00:00Z")
            self.assertEqual(rows[0]["symbol"], "BTC")
            self.assertEqual(float(rows[0]["close"]), 100)
            self.assertEqual(rows[1]["timestamp"], "2024-01-01T02:00:00Z")

    def test_build_prices_csv_downloads_url(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "prices.csv"
            with patch(
                "evocrypto.builder.urlopen",
                return_value=io.BytesIO(RAW_PRICES.encode("utf-8")),
            ) as mocked:
                count = build_prices_csv(
                    [],
                    ["https://example.test/binance_BTCUSDT_1h.csv"],
                    output,
                    price_time="close",
                )
            self.assertEqual(count, 2)
            mocked.assert_called_once()
            with output.open(encoding="utf-8", newline="") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(rows[0]["timestamp"], "2024-01-01T00:00:00Z")
            self.assertEqual(rows[0]["symbol"], "BTC")

    def test_build_articles_csv_reads_rss_dates_and_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            feed = root / "feed.xml"
            feed.write_text(RSS_FEED, encoding="utf-8")
            output = root / "articles.csv"
            count = build_articles_csv([feed], output)
            self.assertEqual(count, 2)
            with output.open(encoding="utf-8", newline="") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(rows[0]["timestamp"], "2024-01-01T00:30:00Z")
            self.assertEqual(rows[0]["title"], "Hack Bitcoin")
            self.assertEqual(rows[0]["source"], "Actualités crypto")
            self.assertEqual(rows[0]["symbols"], "")
            self.assertEqual(rows[1]["title"], "ETF Ethereum")

    def test_parse_feed_reads_atom_entries(self):
        content = """<feed xmlns="http://www.w3.org/2005/Atom">
          <title>Flux Atom</title>
          <entry>
            <title>Pétrole Brent</title>
            <link href="https://example.test/atom"/>
            <published>2024-01-01T02:30:00Z</published>
          </entry>
        </feed>""".encode("utf-8")
        articles = parse_feed(content)
        self.assertEqual(len(articles), 1)
        self.assertEqual(articles[0].title, "Pétrole Brent")
        self.assertEqual(articles[0].url, "https://example.test/atom")
        self.assertEqual(articles[0].source, "Flux Atom")

    def test_cli_builds_both_csv_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            raw = root / "binance_BTCUSDT_1h.csv"
            raw.write_text(RAW_PRICES, encoding="utf-8")
            feed = root / "feed.xml"
            feed.write_text(RSS_FEED, encoding="utf-8")
            prices_output = root / "prices.csv"
            news_output = root / "articles.csv"
            stdout = io.StringIO()
            with redirect_stdout(stdout):
                result = main(
                    [
                        "build-csv",
                        "--price-file",
                        str(raw),
                        "--news-feed",
                        str(feed),
                        "--prices-output",
                        str(prices_output),
                        "--news-output",
                        str(news_output),
                    ]
                )
            self.assertEqual(result, 0)
            summary = json.loads(stdout.getvalue())
            self.assertEqual(summary["price_rows"], 2)
            self.assertEqual(summary["article_rows"], 2)
            self.assertTrue(prices_output.exists())
            self.assertTrue(news_output.exists())


if __name__ == "__main__":
    unittest.main()
