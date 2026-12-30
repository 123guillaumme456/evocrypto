import argparse
import json
from pathlib import Path

from .analysis import analyze_dataset
from .data import load_articles, load_prices
from .symbols import normalize_symbol


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="evocrypto")
    subparsers = parser.add_subparsers(dest="command", required=True)
    analyze_parser = subparsers.add_parser("analyze", help="Analyser des prix et des articles")
    analyze_parser.add_argument("--prices", nargs="+", required=True)
    analyze_parser.add_argument("--news", required=True)
    analyze_parser.add_argument("--symbol", action="append", dest="symbols")
    analyze_parser.add_argument("--price-time", choices=("close", "start"), default="close")
    analyze_parser.add_argument("--horizon-hours", type=int, default=24)
    analyze_parser.add_argument("--threshold-percent", type=float, default=0.1)
    analyze_parser.add_argument("--test-ratio", type=float, default=0.2)
    analyze_parser.add_argument("--min-count", type=int, default=3)
    analyze_parser.add_argument("--top", type=int, default=10)
    analyze_parser.add_argument("--output")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "analyze":
        try:
            selected_symbols = (
                {normalize_symbol(symbol) for symbol in args.symbols} if args.symbols else None
            )
            default_symbol = None
            if len(args.prices) == 1 and args.symbols and len(args.symbols) == 1:
                default_symbol = normalize_symbol(args.symbols[0])
            prices = load_prices(
                args.prices,
                symbols=selected_symbols,
                default_symbol=default_symbol,
                price_time=args.price_time,
            )
            articles = load_articles(args.news)
            report = analyze_dataset(
                prices,
                articles,
                horizon_hours=args.horizon_hours,
                threshold_percent=args.threshold_percent,
                test_ratio=args.test_ratio,
                min_count=args.min_count,
                top=args.top,
            )
            report["parameters"]["price_time"] = args.price_time
        except (OSError, ValueError, json.JSONDecodeError) as error:
            parser.error(str(error))
        output = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        if args.output:
            Path(args.output).write_text(output, encoding="utf-8")
        else:
            print(output, end="")
        return 0
    parser.error("Commande inconnue")
    return 2
