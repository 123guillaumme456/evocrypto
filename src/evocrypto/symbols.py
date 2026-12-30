import re

QUOTE_SUFFIXES = ("USDT", "USDC", "USD", "EUR")


def normalize_symbol(value: str) -> str:
    symbol = re.sub(r"[^A-Z0-9]", "", value.strip().upper())
    for suffix in QUOTE_SUFFIXES:
        if symbol.endswith(suffix) and len(symbol) > len(suffix):
            return symbol[: -len(suffix)]
    return symbol
