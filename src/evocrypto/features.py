import re
import unicodedata

STOPWORDS = frozenset(
    {
        "a", "au", "aux", "avec", "ce", "ces", "dans", "de", "des", "du", "elle",
        "en", "et", "etre", "etait", "etait", "il", "ils", "la", "le", "les", "leur",
        "mais", "ne", "nos", "notre", "ou", "par", "pas", "pour", "qu", "que", "qui",
        "sa", "se", "ses", "son", "sur", "un", "une", "des", "les", "des", "the", "and",
        "of", "to", "in", "on", "for", "with", "is", "are", "after", "before", "says", "say",
    }
)

DOMAIN_KEYWORDS = {
    "macro_economie": (
        "inflation", "banque centrale", "fed", "bce", "taux directeur", "recession", "pib", "dollar",
    ),
    "regulation": (
        "regulation", "reglementation", "sec", "cftc", "mica", "interdiction", "proces",
    ),
    "adoption_institutionnelle": (
        "etf", "institutionnel", "institutionnelle", "fonds", "adoption institutionnelle",
    ),
    "marche_crypto": (
        "liquiditation", "liquidation", "exchange", "stablecoin", "depeg", "faillite", "whale",
    ),
    "technologie_protocol": (
        "upgrade", "mis a jour", "proof of stake", "proof of work", "scalabilite", "fork",
    ),
    "adoption_usage": (
        "paiement", "tokenisation", "defi", "partenariat", "cas d usage",
    ),
    "geopolitique_cybersecurite": (
        "sanction", "conflit", "cyberattaque", "hack", "guerre",
    ),
    "energie_petrole_minage": (
        "petrole", "brent", "wti", "opep", "electricite", "gaz", "minage", "hash rate",
    ),
}

ENTITY_KEYWORDS = {
    "bitcoin": ("bitcoin", "btc"),
    "ethereum": ("ethereum", "ether", "eth"),
    "fed": ("fed", "federal reserve"),
    "sec": ("sec",),
    "opep": ("opep",),
    "brent": ("brent",),
    "wti": ("wti",),
}


def normalize_text(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.lower())
    without_accents = "".join(character for character in decomposed if not unicodedata.combining(character))
    return re.sub(r"[^a-z0-9]+", " ", without_accents).strip()


def _contains_phrase(text: str, phrase: str) -> bool:
    normalized_phrase = normalize_text(phrase)
    if not normalized_phrase:
        return False
    pattern = r"(?<![a-z0-9])" + re.escape(normalized_phrase) + r"(?![a-z0-9])"
    return re.search(pattern, text) is not None


def extract_features(title: str) -> frozenset[str]:
    normalized = normalize_text(title)
    raw_tokens = normalized.split()
    tokens = [
        token
        for token in raw_tokens
        if len(token) >= 3 and token not in STOPWORDS
    ]
    features = {f"word:{token}" for token in tokens}
    features.update(
        f"bigram:{first}_{second}"
        for first, second in zip(raw_tokens, raw_tokens[1:])
        if len(first) >= 3
        and len(second) >= 3
        and first not in STOPWORDS
        and second not in STOPWORDS
    )
    for domain, phrases in DOMAIN_KEYWORDS.items():
        if any(_contains_phrase(normalized, phrase) for phrase in phrases):
            features.add(f"domain:{domain}")
    for entity, phrases in ENTITY_KEYWORDS.items():
        if any(_contains_phrase(normalized, phrase) for phrase in phrases):
            features.add(f"entity:{entity}")
    return frozenset(features)
