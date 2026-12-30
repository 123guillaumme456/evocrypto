from bisect import bisect_left
from datetime import timedelta
from math import sqrt

from .features import extract_features
from .model import build_model_report
from .models import Article, Observation, PricePoint
from .symbols import normalize_symbol


def _label(return_pct: float, threshold_percent: float) -> str:
    if return_pct == 0:
        return "flat"
    if return_pct >= threshold_percent:
        return "up"
    if return_pct <= -threshold_percent:
        return "down"
    return "flat"


def build_observations(
    prices: dict[str, list[PricePoint]],
    articles: list[Article],
    horizon_hours: int = 24,
    threshold_percent: float = 0.1,
) -> list[Observation]:
    if horizon_hours < 1:
        raise ValueError("horizon_hours doit être supérieur ou égal à 1")
    if threshold_percent < 0:
        raise ValueError("threshold_percent doit être positif ou nul")
    observations = []
    for symbol, points in prices.items():
        symbol = normalize_symbol(symbol)
        if not points:
            continue
        closes = {point.timestamp: point.close for point in points}
        timestamps = sorted(closes)
        for article in articles:
            article_symbols = {normalize_symbol(article_symbol) for article_symbol in article.symbols}
            if article_symbols and symbol not in article_symbols:
                continue
            base_index = bisect_left(timestamps, article.timestamp) - 1
            if base_index < 0:
                continue
            base_timestamp = timestamps[base_index]
            target_index = bisect_left(
                timestamps, article.timestamp + timedelta(hours=horizon_hours)
            )
            if target_index >= len(timestamps):
                continue
            target_timestamp = timestamps[target_index]
            if target_timestamp <= article.timestamp:
                continue
            base_close = closes[base_timestamp]
            target_close = closes[target_timestamp]
            if base_close <= 0 or target_close <= 0:
                raise ValueError("Les cours doivent être strictement positifs")
            return_pct = (target_close / base_close - 1) * 100
            observations.append(
                Observation(
                    symbol=symbol,
                    timestamp=article.timestamp,
                    target_timestamp=target_timestamp,
                    features=extract_features(article.title),
                    return_pct=return_pct,
                    label=_label(return_pct, threshold_percent),
                )
            )
    return sorted(observations, key=lambda observation: (observation.symbol, observation.timestamp))


def split_chronological(
    observations: list[Observation], test_ratio: float = 0.2
) -> tuple[list[Observation], list[Observation]]:
    if not 0 < test_ratio < 1:
        raise ValueError("test_ratio doit être compris entre 0 et 1")
    train = []
    test = []
    symbols = sorted({observation.symbol for observation in observations})
    for symbol in symbols:
        symbol_observations = sorted(
            (observation for observation in observations if observation.symbol == symbol),
            key=lambda observation: observation.timestamp,
        )
        if len(symbol_observations) < 2:
            train.extend(symbol_observations)
            continue
        split_index = int(len(symbol_observations) * (1 - test_ratio))
        split_index = max(1, min(split_index, len(symbol_observations) - 1))
        test_start = symbol_observations[split_index].timestamp
        train.extend(
            observation
            for observation in symbol_observations[:split_index]
            if observation.target_timestamp < test_start
        )
        test.extend(symbol_observations[split_index:])
    return train, test


def _mean(values: list[float]) -> float:
    return sum(values) / len(values)


def _correlation(binary_values: list[int], returns: list[float]) -> float:
    if len(binary_values) < 2:
        return 0.0
    mean_binary = _mean(binary_values)
    mean_return = _mean(returns)
    numerator = sum(
        (binary - mean_binary) * (return_pct - mean_return)
        for binary, return_pct in zip(binary_values, returns)
    )
    binary_variance = sum((binary - mean_binary) ** 2 for binary in binary_values)
    return_variance = sum((return_pct - mean_return) ** 2 for return_pct in returns)
    denominator = sqrt(binary_variance * return_variance)
    return numerator / denominator if denominator else 0.0


def _up_rate(observations: list[Observation]) -> float | None:
    labeled = [observation for observation in observations if observation.label in {"up", "down"}]
    if not labeled:
        return None
    return 100 * sum(observation.label == "up" for observation in labeled) / len(labeled)


def compute_associations(
    observations: list[Observation], min_count: int = 3, top: int = 10
) -> dict[str, list[dict]]:
    if min_count < 1 or top < 1:
        raise ValueError("min_count et top doivent être supérieurs ou égaux à 1")
    features = sorted({feature for observation in observations for feature in observation.features})
    returns = [observation.return_pct for observation in observations]
    associations = []
    for feature in features:
        binary_values = [int(feature in observation.features) for observation in observations]
        present = [observation for observation in observations if feature in observation.features]
        absent = [observation for observation in observations if feature not in observation.features]
        if len(present) < min_count or len(absent) < min_count:
            continue
        present_returns = [observation.return_pct for observation in present]
        absent_returns = [observation.return_pct for observation in absent]
        present_mean = _mean(present_returns)
        absent_mean = _mean(absent_returns)
        associations.append(
            {
                "feature": feature,
                "support": len(present),
                "mean_return_present_pct": present_mean,
                "mean_return_absent_pct": absent_mean,
                "effect_pct": present_mean - absent_mean,
                "correlation": _correlation(binary_values, returns),
                "up_rate_present_pct": _up_rate(present),
                "up_rate_absent_pct": _up_rate(absent),
            }
        )
    positive = sorted(
        (association for association in associations if association["effect_pct"] > 0),
        key=lambda association: association["effect_pct"],
        reverse=True,
    )[:top]
    negative = sorted(
        (association for association in associations if association["effect_pct"] < 0),
        key=lambda association: association["effect_pct"],
    )[:top]
    return {"positive": positive, "negative": negative}


def analyze_dataset(
    prices: dict[str, list[PricePoint]],
    articles: list[Article],
    horizon_hours: int = 24,
    threshold_percent: float = 0.1,
    test_ratio: float = 0.2,
    min_count: int = 3,
    top: int = 10,
) -> dict:
    normalized_prices = {}
    for symbol, points in prices.items():
        normalized_prices.setdefault(normalize_symbol(symbol), []).extend(points)
    observations = build_observations(normalized_prices, articles, horizon_hours, threshold_percent)
    if not observations:
        raise ValueError("Aucune observation exploitable; vérifiez les dates, symboles et l'horizon")
    train, test = split_chronological(observations, test_ratio)
    symbol_reports = []
    for symbol in sorted(normalized_prices):
        symbol_observations = [observation for observation in observations if observation.symbol == symbol]
        symbol_train = [observation for observation in train if observation.symbol == symbol]
        symbol_test = [observation for observation in test if observation.symbol == symbol]
        associations = compute_associations(symbol_train, min_count=min_count, top=top)
        symbol_reports.append(
            {
                "symbol": symbol,
                "observations": len(symbol_observations),
                "train_observations": len(symbol_train),
                "test_observations": len(symbol_test),
                "positive_features": associations["positive"],
                "negative_features": associations["negative"],
                "model": build_model_report(symbol_train, symbol_test),
            }
        )
    return {
        "parameters": {
            "horizon_hours": horizon_hours,
            "threshold_percent": threshold_percent,
            "test_ratio": test_ratio,
            "min_count": min_count,
            "top": top,
        },
        "symbols": symbol_reports,
    }
