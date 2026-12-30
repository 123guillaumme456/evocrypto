import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from evocrypto.data import load_articles, load_prices, parse_timestamp


class DataTests(unittest.TestCase):
    def test_loads_and_filters_normalized_prices(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "prices.csv"
            path.write_text(
                "timestamp,symbol,close\n"
                "2024-01-01T01:00:00Z,BTC,110\n"
                "2024-01-01T00:00:00Z,BTC,100\n"
                "2024-01-01T00:00:00Z,ETH,200\n",
                encoding="utf-8",
            )
            prices = load_prices([path])
            self.assertEqual(set(prices), {"BTC", "ETH"})
            self.assertEqual([point.close for point in prices["BTC"]], [100, 110])
            filtered = load_prices([path], symbols={"btc"})
            self.assertEqual(set(filtered), {"BTC"})

    def test_infers_cryptodatadownload_symbol_and_converts_start_time(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "binance_BTCUSDT_1h.csv"
            path.write_text(
                "Date,Open,High,Low,Close,Volume\n"
                "2024-01-01 00:00:00,100,101,99,100,10\n",
                encoding="utf-8",
            )
            prices = load_prices([path], price_time="start")
            self.assertEqual(set(prices), {"BTC"})
            self.assertEqual(
                prices["BTC"][0].timestamp,
                datetime(2024, 1, 1, 1, 0, tzinfo=timezone.utc),
            )

    def test_skips_cryptodatadownload_metadata_line(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "binance_BTCUSDT_1h.csv"
            path.write_text(
                "https://www.CryptoDataDownload.com\n"
                "Unix,Date,Symbol,Open,High,Low,Close,Volume BTC,Volume USDT,tradecount\n"
                "1704067200000,2024-01-01 00:00:00,BTCUSDT,100,101,99,100,10,20,1\n",
                encoding="utf-8",
            )
            prices = load_prices([path], price_time="start")
            self.assertEqual(set(prices), {"BTC"})
            self.assertEqual(prices["BTC"][0].close, 100)
            self.assertEqual(
                prices["BTC"][0].timestamp,
                datetime(2024, 1, 1, 1, 0, tzinfo=timezone.utc),
            )

    def test_normalizes_pair_symbols(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "prices.csv"
            path.write_text(
                "timestamp,symbol,close\n2024-01-01T00:00:00Z,BTCUSDT,100\n",
                encoding="utf-8",
            )
            prices = load_prices([path], symbols={"BTC"})
            self.assertEqual(set(prices), {"BTC"})

    def test_explicit_symbol_supports_generic_filename(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "prices_1h.csv"
            path.write_text(
                "Date,Close\n2024-01-01 00:00:00,100\n",
                encoding="utf-8",
            )
            prices = load_prices([path], default_symbol="BTC")
            self.assertEqual(set(prices), {"BTC"})

    def test_rejects_conflicting_explicit_symbol(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "binance_BTCUSDT_1h.csv"
            path.write_text("Date,Close\n2024-01-01 00:00:00,100\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                load_prices([path], default_symbol="ETH")

    def test_loads_jsonl_articles(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "articles.jsonl"
            path.write_text(
                '{"published_at":"2024-01-01T00:30:00Z","title":"Hack Bitcoin",'
                '"symbols":["btc"],"source":"Example","url":"https://example.com"}\n',
                encoding="utf-8",
            )
            articles = load_articles(path)
            self.assertEqual(len(articles), 1)
            self.assertEqual(articles[0].symbols, ("BTC",))
            self.assertEqual(articles[0].source, "Example")

    def test_rejects_invalid_close(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "prices.csv"
            path.write_text(
                "timestamp,symbol,close\n2024-01-01T00:00:00Z,BTC,-1\n",
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                load_prices([path])

    def test_parse_timestamp_defaults_to_utc(self):
        self.assertEqual(
            parse_timestamp("2024-01-01 00:00:00"),
            datetime(2024, 1, 1, tzinfo=timezone.utc),
        )


if __name__ == "__main__":
    unittest.main()
