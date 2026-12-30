import unittest
from datetime import datetime, timedelta, timezone

from evocrypto.analysis import build_observations, compute_associations, split_chronological
from evocrypto.models import Article, Observation, PricePoint


def at(hour):
    return datetime(2024, 1, 1, hour, tzinfo=timezone.utc)


def observation(timestamp, target, features, return_pct, label):
    return Observation(
        symbol="BTC",
        timestamp=timestamp,
        target_timestamp=target,
        features=frozenset(features),
        return_pct=return_pct,
        label=label,
    )


class AnalysisTests(unittest.TestCase):
    def test_observation_uses_prior_close_and_future_target(self):
        prices = {
            "BTC": [
                PricePoint(at(0), 100),
                PricePoint(at(1), 110),
                PricePoint(at(2), 99),
                PricePoint(at(3), 108.9),
            ]
        }
        articles = [
            Article(timestamp=at(0) + timedelta(minutes=30), title="Hack Bitcoin", symbols=("BTC",))
        ]
        observations = build_observations(prices, articles, horizon_hours=1, threshold_percent=0.1)
        self.assertEqual(len(observations), 1)
        observed = observations[0]
        self.assertEqual(observed.timestamp, at(0) + timedelta(minutes=30))
        self.assertEqual(observed.target_timestamp, at(2))
        self.assertAlmostEqual(observed.return_pct, -1.0)
        self.assertEqual(observed.label, "down")

    def test_article_before_first_close_is_ignored(self):
        prices = {"BTC": [PricePoint(at(1), 100), PricePoint(at(2), 110)]}
        articles = [Article(timestamp=at(0), title="Bitcoin")]
        self.assertEqual(build_observations(prices, articles, horizon_hours=1), [])

    def test_article_at_close_uses_strictly_prior_close(self):
        prices = {
            "BTC": [PricePoint(at(0), 100), PricePoint(at(1), 110), PricePoint(at(2), 99)]
        }
        articles = [Article(timestamp=at(1), title="Bitcoin")]
        observed = build_observations(prices, articles, horizon_hours=1)[0]
        self.assertEqual(observed.target_timestamp, at(2))
        self.assertAlmostEqual(observed.return_pct, -1.0)

    def test_symbol_filter_and_market_wide_article(self):
        prices = {
            "BTC": [PricePoint(at(0), 100), PricePoint(at(1), 110), PricePoint(at(2), 120)],
            "ETH": [PricePoint(at(0), 200), PricePoint(at(1), 220), PricePoint(at(2), 240)],
        }
        tagged = [Article(timestamp=at(0) + timedelta(minutes=30), title="Bitcoin", symbols=("BTC",))]
        self.assertEqual({item.symbol for item in build_observations(prices, tagged, 1)}, {"BTC"})
        market_wide = [Article(timestamp=at(0) + timedelta(minutes=30), title="Marché")]
        self.assertEqual(
            {item.symbol for item in build_observations(prices, market_wide, 1)},
            {"BTC", "ETH"},
        )

    def test_chronological_split_purges_overlapping_labels(self):
        observations = [
            observation(at(hour), at(hour + 1), {"word:test"}, 1, "up")
            for hour in range(5)
        ]
        train, test = split_chronological(observations, test_ratio=0.2)
        self.assertEqual([item.timestamp for item in train], [at(0), at(1), at(2)])
        self.assertEqual([item.timestamp for item in test], [at(4)])
        self.assertTrue(all(item.target_timestamp < at(4) for item in train))

    def test_associations_identify_positive_and_negative_features(self):
        observations = [
            observation(at(0), at(1), {"word:good"}, 2, "up"),
            observation(at(1), at(2), {"word:good"}, 4, "up"),
            observation(at(2), at(3), {"word:bad"}, -2, "down"),
            observation(at(3), at(4), {"word:bad"}, -4, "down"),
        ]
        associations = compute_associations(observations, min_count=1, top=2)
        self.assertEqual(associations["positive"][0]["feature"], "word:good")
        self.assertEqual(associations["negative"][0]["feature"], "word:bad")
        self.assertGreater(associations["positive"][0]["correlation"], 0)
        self.assertLess(associations["negative"][0]["correlation"], 0)


if __name__ == "__main__":
    unittest.main()
