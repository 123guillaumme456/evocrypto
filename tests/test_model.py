import unittest
from datetime import datetime, timedelta, timezone

from evocrypto.model import MultinomialNaiveBayes, evaluate_model
from evocrypto.models import Observation


def observation(hour, feature, label):
    timestamp = datetime(2024, 1, 1, hour, tzinfo=timezone.utc)
    return Observation(
        symbol="BTC",
        timestamp=timestamp,
        target_timestamp=timestamp + timedelta(hours=1),
        features=frozenset({feature}),
        return_pct=1 if label == "up" else -1,
        label=label,
    )


class ModelTests(unittest.TestCase):
    def test_naive_bayes_learns_feature_association(self):
        train = [
            observation(0, "word:good", "up"),
            observation(1, "word:good", "up"),
            observation(2, "word:bad", "down"),
            observation(3, "word:bad", "down"),
        ]
        model = MultinomialNaiveBayes().fit(train)
        self.assertEqual(model.predict(frozenset({"word:good"})), "up")
        self.assertEqual(model.predict(frozenset({"word:bad"})), "down")
        report = evaluate_model(model, train)
        self.assertTrue(report["available"])
        self.assertEqual(report["accuracy"], 1.0)

    def test_model_requires_two_classes(self):
        with self.assertRaises(ValueError):
            MultinomialNaiveBayes().fit([observation(0, "word:good", "up")])


if __name__ == "__main__":
    unittest.main()
