import argparse
import json
from pathlib import Path

from .analysis import analyze_dataset
from .builder import build_articles_csv, build_prices_csv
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

    build_csv_parser = subparsers.add_parser("build-csv", help="Construire les CSV d’entrée")
    build_csv_parser.add_argument("--price-file", action="append", default=[], help="CSV de prix local")
    build_csv_parser.add_argument("--price-url", action="append", default=[], help="URL d’un CSV de prix")
    build_csv_parser.add_argument("--news-feed", action="append", default=[], help="Flux RSS/Atom ou fichier XML local")
    build_csv_parser.add_argument("--prices-output", help="Chemin du CSV de prix à créer")
    build_csv_parser.add_argument("--news-output", help="Chemin du CSV d’articles à créer")
    build_csv_parser.add_argument("--symbol", action="append", dest="symbols", help="Filtrer les prix par symbole")
    build_csv_parser.add_argument("--price-time", choices=("close", "start"), default="start")
    build_csv_parser.add_argument("--timeout", type=float, default=30, help="Timeout des téléchargements en secondes")
    return parser


def _build_csv(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    try:
        has_prices = bool(args.price_file or args.price_url)
        has_news = bool(args.news_feed)
        if not has_prices and not has_news:
            raise ValueError("Fournissez des prix et/ou des flux d’actualités")
        if has_prices != bool(args.prices_output):
            raise ValueError("Utilisez --prices-output avec --price-file ou --price-url")
        if has_news != bool(args.news_output):
            raise ValueError("Utilisez --news-output avec --news-feed")
        if args.prices_output and args.news_output:
            if Path(args.prices_output).absolute() == Path(args.news_output).absolute():
                raise ValueError("Les sorties prix et articles doivent avoir des chemins différents")
        if args.timeout <= 0:
            raise ValueError("timeout doit être supérieur à zéro")
        selected_symbols = (
            {normalize_symbol(symbol) for symbol in args.symbols} if args.symbols else None
        )
        price_rows = 0
        article_rows = 0
        if has_prices:
            price_rows = build_prices_csv(
                args.price_file,
                args.price_url,
                args.prices_output,
                symbols=selected_symbols,
                price_time=args.price_time,
                timeout=args.timeout,
            )
        if has_news:
            article_rows = build_articles_csv(
                args.news_feed,
                args.news_output,
                timeout=args.timeout,
            )
    except (OSError, ValueError) as error:
        parser.error(str(error))
    summary = {
        "prices_output": args.prices_output,
        "price_rows": price_rows,
        "news_output": args.news_output,
        "article_rows": article_rows,
    }
    print(json.dumps(summary, ensure_ascii=False))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "build-csv":
        return _build_csv(args, parser)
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
