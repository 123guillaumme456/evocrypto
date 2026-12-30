import math
from collections import Counter

from .models import Observation


class MultinomialNaiveBayes:
    def __init__(self, alpha: float = 1.0):
        self.alpha = alpha
        self.classes_: list[str] = []
        self.vocabulary_: set[str] = set()
        self.log_priors_: dict[str, float] = {}
        self.feature_counts_: dict[str, Counter[str]] = {}
        self.denominators_: dict[str, float] = {}

    def fit(self, observations: list[Observation]):
        labeled = [observation for observation in observations if observation.label in {"up", "down"}]
        self.classes_ = sorted({observation.label for observation in labeled})
        if len(self.classes_) < 2:
            raise ValueError("Le modèle nécessite au moins deux classes dans les données d apprentissage")
        self.vocabulary_ = {
            feature
            for observation in labeled
            for feature in observation.features
        }
        class_counts = Counter(observation.label for observation in labeled)
        total_count = len(labeled)
        self.log_priors_ = {
            label: math.log(class_counts[label] / total_count)
            for label in self.classes_
        }
        self.feature_counts_ = {label: Counter() for label in self.classes_}
        for observation in labeled:
            self.feature_counts_[observation.label].update(observation.features)
        vocabulary_size = max(len(self.vocabulary_), 1)
        self.denominators_ = {
            label: sum(self.feature_counts_[label].values()) + self.alpha * vocabulary_size
            for label in self.classes_
        }
        return self

    def predict(self, features: frozenset[str]) -> str:
        if not self.classes_:
            raise ValueError("Le modèle n a pas été entraîné")
        scores = {}
        for label in self.classes_:
            score = self.log_priors_[label]
            for feature in features:
                if feature not in self.vocabulary_:
                    continue
                probability = (
                    self.feature_counts_[label][feature] + self.alpha
                ) / self.denominators_[label]
                score += math.log(probability)
            scores[label] = score
        return max(self.classes_, key=lambda label: scores[label])


def evaluate_model(model: MultinomialNaiveBayes, observations: list[Observation]) -> dict:
    labeled = [observation for observation in observations if observation.label in {"up", "down"}]
    if not labeled:
        return {"available": False, "reason": "Aucune observation de test up/down"}
    confusion = {
        actual: {predicted: 0 for predicted in model.classes_}
        for actual in model.classes_
    }
    correct = 0
    for observation in labeled:
        predicted = model.predict(observation.features)
        confusion[observation.label][predicted] += 1
        correct += predicted == observation.label
    recalls = []
    for actual in model.classes_:
        support = sum(confusion[actual].values())
        if support:
            recalls.append(confusion[actual][actual] / support)
    return {
        "available": True,
        "accuracy": correct / len(labeled),
        "balanced_accuracy": sum(recalls) / len(recalls) if recalls else None,
        "classes": model.classes_,
        "confusion_matrix": confusion,
        "test_observations": len(labeled),
    }


def build_model_report(train: list[Observation], test: list[Observation]) -> dict:
    try:
        model = MultinomialNaiveBayes().fit(train)
    except ValueError as error:
        return {"available": False, "reason": str(error)}
    return evaluate_model(model, test)
