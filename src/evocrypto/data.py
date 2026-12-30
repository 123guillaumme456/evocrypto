import csv
import json
import math
import re
from itertools import chain
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from .models import Article, PricePoint
from .symbols import normalize_symbol

TIMESTAMP_FIELDS = (
    "timestamp", "date", "datetime", "time", "published_at", "publishedat", "publication_date",
)
SYMBOL_FIELDS = ("symbol", "crypto", "asset")
CLOSE_FIELDS = ("close", "price", "close_price")
TITLE_FIELDS = ("title", "titre", "headline")


def parse_timestamp(value: str) -> datetime:
    text = value.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        parsed = None
        for format_string in ("%Y-%m-%d %H:%M:%S", "%d/%m/%Y %H:%M:%S"):
            try:
                parsed = datetime.strptime(text, format_string)
                break
            except ValueError:
                continue
        if parsed is None:
            raise ValueError(f"Horodatage invalide: {value}") from None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _field(record: dict[str, Any], names: tuple[str, ...]) -> Any:
    normalized = {
        str(key).strip().lower(): value
        for key, value in record.items()
        if key is not None
    }
    for name in names:
        value = normalized.get(name)
        if value is not None and str(value).strip():
            return value
    return None


def _symbols(value: Any) -> tuple[str, ...]:
    if value is None:
        return ()
    if isinstance(value, (list, tuple, set)):
        items = value
    else:
        items = re.split(r"[|;,]", str(value))
    normalized = {normalize_symbol(str(item)) for item in items if str(item).strip()}
    return tuple(sorted(symbol for symbol in normalized if symbol))


def _infer_symbol(path: Path) -> str | None:
    stem = path.stem
    match = re.search(r"(?:^|_)([A-Za-z0-9]+?)(USDT|USDC|USD|EUR)_1h$", stem, re.IGNORECASE)
    if match:
        return match.group(1).upper()
    match = re.search(r"(?:^|_)([A-Z0-9]+)_1h$", stem)
    if match:
        return match.group(1)
    return None


def _is_price_header(line: str) -> bool:
    try:
        fields = {
            field.strip().lower()
            for field in next(csv.reader([line]), [])
        }
    except csv.Error:
        return False
    return any(field in fields for field in TIMESTAMP_FIELDS) and any(
        field in fields for field in CLOSE_FIELDS
    )


def load_prices(
    paths: list[str | Path] | str | Path,
    symbols: set[str] | None = None,
    default_symbol: str | None = None,
    price_time: str = "close",
) -> dict[str, list[PricePoint]]:
    if isinstance(paths, (str, Path)):
        paths = [paths]
    if price_time not in {"close", "start"}:
        raise ValueError("price_time doit être 'close' ou 'start'")
    selected = {normalize_symbol(symbol) for symbol in symbols} if symbols else None
    normalized_default = normalize_symbol(default_symbol) if default_symbol else None
    prices: dict[str, dict[datetime, float]] = {}
    for path_value in paths:
        path = Path(path_value)
        inferred_symbol = _infer_symbol(path)
        with path.open(encoding="utf-8-sig", newline="") as handle:
            header = None
            for line in handle:
                if _is_price_header(line):
                    header = line
                    break
            if header is None:
                raise ValueError(f"Colonnes timestamp et close requises dans {path}")
            reader = csv.DictReader(chain([header], handle))
            for row in reader:
                timestamp_value = _field(row, TIMESTAMP_FIELDS)
                close_value = _field(row, CLOSE_FIELDS)
                if timestamp_value is None or close_value is None:
                    raise ValueError(f"Colonnes timestamp et close requises dans {path}")
                symbol_value = _field(row, SYMBOL_FIELDS)
                if symbol_value is None:
                    if (
                        normalized_default
                        and inferred_symbol
                        and normalized_default != inferred_symbol
                    ):
                        raise ValueError(
                            f"Le symbole --symbol {default_symbol} ne correspond pas au fichier {path}"
                        )
                    symbol_value = normalized_default or inferred_symbol
                if symbol_value is None:
                    raise ValueError(
                        f"Colonne symbol requise, nom de fichier reconnaissance ou --symbol: {path}"
                    )
                symbol = normalize_symbol(str(symbol_value))
                if not symbol:
                    raise ValueError(f"Symbole invalide dans {path}")
                if selected is not None and symbol not in selected:
                    continue
                timestamp = parse_timestamp(str(timestamp_value))
                if price_time == "start":
                    timestamp += timedelta(hours=1)
                close = float(close_value)
                if not math.isfinite(close) or close <= 0:
                    raise ValueError(f"Cours invalide dans {path}: {close_value}")
                prices.setdefault(symbol, {})[timestamp] = close
    if not prices:
        raise ValueError("Aucune donnée de prix valide après filtrage")
    return {
        symbol: [PricePoint(timestamp, close) for timestamp, close in sorted(values.items())]
        for symbol, values in prices.items()
    }


def _records(path: Path) -> list[dict[str, Any]]:
    suffix = path.suffix.lower()
    if suffix == ".jsonl":
        with path.open(encoding="utf-8-sig") as handle:
            records = [json.loads(line) for line in handle if line.strip()]
    elif suffix == ".json":
        with path.open(encoding="utf-8-sig") as handle:
            data = json.load(handle)
        if isinstance(data, dict):
            data = data.get("articles", [])
        if not isinstance(data, list):
            raise ValueError(f"Le fichier JSON doit contenir une liste d'articles: {path}")
        records = data
    elif suffix == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as handle:
            records = list(csv.DictReader(handle))
    else:
        raise ValueError(f"Format d'articles non supporté: {path}")
    if not all(isinstance(record, dict) for record in records):
        raise ValueError(f"Chaque article doit être un objet: {path}")
    return records


def load_articles(path_value: str | Path) -> list[Article]:
    path = Path(path_value)
    articles = []
    for record in _records(path):
        timestamp_value = _field(record, TIMESTAMP_FIELDS)
        title_value = _field(record, TITLE_FIELDS)
        if timestamp_value is None or title_value is None:
            raise ValueError(f"Champs timestamp et title requis dans {path}")
        source_value = _field(record, ("source",))
        url_value = _field(record, ("url", "link"))
        articles.append(
            Article(
                timestamp=parse_timestamp(str(timestamp_value)),
                title=str(title_value),
                symbols=_symbols(_field(record, ("symbols", "symbol", "cryptos", "crypto"))),
                source=str(source_value or ""),
                url=str(url_value or ""),
            )
        )
    return sorted(articles, key=lambda article: article.timestamp)
