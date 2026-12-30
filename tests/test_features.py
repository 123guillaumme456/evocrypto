import unittest

from evocrypto.features import extract_features, normalize_text


class FeatureTests(unittest.TestCase):
    def test_normalizes_accents_and_punctuation(self):
        self.assertEqual(normalize_text("Régulation & pétrole!"), "regulation petrole")

    def test_extracts_words_bigrams_domains_and_entities(self):
        features = extract_features("La Fed relève les taux et le pétrole Brent monte")
        self.assertIn("word:fed", features)
        self.assertIn("bigram:petrole_brent", features)
        self.assertIn("domain:macro_economie", features)
        self.assertIn("domain:energie_petrole_minage", features)
        self.assertIn("entity:fed", features)
        self.assertIn("entity:brent", features)

    def test_bigram_does_not_cross_stopwords(self):
        features = extract_features("Bitcoin de la banque")
        self.assertNotIn("bigram:bitcoin_banque", features)


if __name__ == "__main__":
    unittest.main()
