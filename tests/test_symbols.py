import unittest

from evocrypto.symbols import normalize_symbol


class SymbolTests(unittest.TestCase):
    def test_normalizes_pairs_and_separators(self):
        cases = {
            "BTCUSDT": "BTC",
            "ETHUSD": "ETH",
            "BTC-USDC": "BTC",
            "btc_usdt": "BTC",
            "BTC": "BTC",
            "USDC": "USDC",
            "USDT": "USDT",
        }
        for value, expected in cases.items():
            with self.subTest(value=value):
                self.assertEqual(normalize_symbol(value), expected)


if __name__ == "__main__":
    unittest.main()
