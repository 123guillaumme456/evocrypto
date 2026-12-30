from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class PricePoint:
    timestamp: datetime
    close: float


@dataclass(frozen=True)
class Article:
    timestamp: datetime
    title: str
    symbols: tuple[str, ...] = ()
    source: str = ""
    url: str = ""


@dataclass(frozen=True)
class Observation:
    symbol: str
    timestamp: datetime
    target_timestamp: datetime
    features: frozenset[str]
    return_pct: float
    label: str
