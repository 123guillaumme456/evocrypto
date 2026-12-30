import csv
import re
import tempfile
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import unquote, urlparse
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET

from .data import load_prices, parse_timestamp
from .models import Article
from .symbols import normalize_symbol

PRICE_FIELDS = ("timestamp", "symbol", "close")
ARTICLE_FIELDS = ("timestamp", "title", "symbols", "source", "url")


def _utc_text(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _is_url(value: str) -> bool:
    return urlparse(value).scheme.lower() in {"http", "https", "file"}


def _read_bytes(source: str | Path, timeout: float) -> bytes:
    text = str(source)
    if not _is_url(text):
        return Path(source).read_bytes()
    request = Request(text, headers={"User-Agent": "evocrypto/0.1"})
    try:
        with urlopen(request, timeout=timeout) as response:
            return response.read()
    except HTTPError as error:
        raise ValueError(f"Source distante indisponible (HTTP {error.code})") from error
    except (URLError, TimeoutError, OSError) as error:
        raise ValueError("Impossible de lire la source distante") from error


def _download_name(url: str, index: int) -> str:
    name = Path(unquote(urlparse(url).path)).name
    name = re.sub(r"[^A-Za-z0-9_.-]+", "_", name)
    if not name or name in {".", ".."}:
        name = "prices_1h.csv"
    return f"{index}_{name}"


def _write_csv(path_value: str | Path, fields: tuple[str, ...], rows: list[dict[str, str]]) -> None:
    path = Path(path_value)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def build_prices_csv(
    price_files: list[str | Path],
    price_urls: list[str],
    output: str | Path,
    symbols: set[str] | None = None,
    default_symbol: str | None = None,
    price_time: str = "start",
    timeout: float = 30,
) -> int:
    if timeout <= 0:
        raise ValueError("timeout doit être supérieur à zéro")
    inputs = [Path(path) for path in price_files]
    with tempfile.TemporaryDirectory() as directory:
        for index, url in enumerate(price_urls):
            target = Path(directory) / _download_name(url, index)
            target.write_bytes(_read_bytes(url, timeout))
            inputs.append(target)
        if not inputs:
            raise ValueError("Fournissez au moins un --price-file ou --price-url")
        selected = {normalize_symbol(symbol) for symbol in symbols} if symbols else None
        if default_symbol is None and len(inputs) == 1 and selected and len(selected) == 1:
            default_symbol = next(iter(selected))
        prices = load_prices(
            inputs,
            symbols=selected,
            default_symbol=default_symbol,
            price_time=price_time,
        )
    points = sorted(
        (
            (point.timestamp, symbol, point.close)
            for symbol, symbol_points in prices.items()
            for point in symbol_points
        ),
        key=lambda item: (item[0], item[1]),
    )
    rows = [
        {
            "timestamp": _utc_text(timestamp),
            "symbol": symbol,
            "close": str(close),
        }
        for timestamp, symbol, close in points
    ]
    _write_csv(output, PRICE_FIELDS, rows)
    return len(rows)


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def _element_text(element: ET.Element) -> str:
    return " ".join("".join(element.itertext()).split())


def _direct_text(element: ET.Element, names: set[str]) -> str:
    for child in element:
        if _local_name(child.tag) in names:
            text = _element_text(child)
            if text:
                return text
    return ""


def _item_link(item: ET.Element) -> str:
    for child in item:
        if _local_name(child.tag) != "link":
            continue
        href = child.attrib.get("href", "").strip()
        if href:
            return href
        text = _element_text(child)
        if text:
            return text
    return ""


def _parse_feed_date(value: str) -> datetime:
    try:
        return parse_timestamp(value)
    except ValueError:
        try:
            parsed = parsedate_to_datetime(value)
        except (TypeError, ValueError):
            raise ValueError(f"Horodatage de flux invalide: {value}") from None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def parse_feed(content: bytes) -> list[Article]:
    try:
        root = ET.fromstring(content)
    except ET.ParseError as error:
        raise ValueError("Flux RSS/Atom invalide") from error
    container = root
    for child in root:
        if _local_name(child.tag) == "channel":
            container = child
            break
    feed_title = _direct_text(container, {"title"}) or _direct_text(root, {"title"})
    items = [
        element
        for element in container
        if _local_name(element.tag) in {"item", "entry"}
    ]
    if not items:
        items = [
            element
            for element in root.iter()
            if _local_name(element.tag) in {"item", "entry"}
        ]
    articles = []
    for item in items:
        title = _direct_text(item, {"title"})
        date_value = _direct_text(item, {"pubdate", "published", "updated", "date"})
        if not title or not date_value:
            continue
        try:
            timestamp = _parse_feed_date(date_value)
        except ValueError:
            continue
        articles.append(
            Article(
                timestamp=timestamp,
                title=title,
                symbols=(),
                source=feed_title or "Flux RSS",
                url=_item_link(item),
            )
        )
    return sorted(articles, key=lambda article: (article.timestamp, article.title))


def build_articles_csv(
    feeds: list[str | Path],
    output: str | Path,
    timeout: float = 30,
) -> int:
    if timeout <= 0:
        raise ValueError("timeout doit être supérieur à zéro")
    if not feeds:
        raise ValueError("Fournissez au moins un --news-feed")
    articles = []
    for feed in feeds:
        articles.extend(parse_feed(_read_bytes(feed, timeout)))
    if not articles:
        raise ValueError("Aucun article exploitable dans les flux fournis")
    articles.sort(key=lambda article: (article.timestamp, article.title, article.source, article.url))
    unique = {}
    for article in articles:
        key = article.url or (article.timestamp, article.title, article.source)
        unique.setdefault(key, article)
    rows = [
        {
            "timestamp": _utc_text(article.timestamp),
            "title": article.title,
            "symbols": "|".join(article.symbols),
            "source": article.source,
            "url": article.url,
        }
        for article in unique.values()
    ]
    _write_csv(output, ARTICLE_FIELDS, rows)
    return len(rows)
