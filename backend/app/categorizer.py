"""Expense categoriser: a small scikit-learn text classifier.

Trained in-process from `data/expense_seed.csv` every time the app starts
(about 150 rows, under a second), so no model binary is stored anywhere.
Training is deterministic, so the result is shared by every app built in the
same process (the test suite builds dozens).
"""
import csv
from functools import lru_cache
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline, make_union

SEED_PATH = Path(__file__).resolve().parent / "data" / "expense_seed.csv"
FALLBACK = "other"
# Below this probability the guess is not trusted and FALLBACK is returned.
# With ~10 classes a clueless model sits near 0.1, so 0.25 is well clear of that.
MIN_CONFIDENCE = 0.25


def load_seed(path: Path = SEED_PATH) -> tuple[list[str], list[str]]:
    with open(path, newline="") as f:
        rows = list(csv.DictReader(f))
    return [r["description"] for r in rows], [r["category"] for r in rows]


class ExpenseCategorizer:
    def __init__(self, descriptions: list[str], categories: list[str]):
        # Word n-grams catch whole words ("rent", "bill"); character n-grams
        # catch brands, plurals and spelling variants ("groceries"/"grocery").
        features = make_union(
            TfidfVectorizer(analyzer="word", ngram_range=(1, 2), sublinear_tf=True),
            TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True),
        )
        self.pipeline = make_pipeline(features, LogisticRegression(C=10, max_iter=2000))
        self.pipeline.fit(descriptions, categories)

    @classmethod
    def from_seed(cls, path: Path = SEED_PATH) -> "ExpenseCategorizer":
        return _trained_from(Path(path))

    def predict(self, description: str) -> tuple[str, float]:
        """Return (category, confidence in 0..1)."""
        features = self.pipeline[0].transform([description])
        if features.nnz == 0:  # no known word or character n-gram at all
            return FALLBACK, 0.0
        probabilities = self.pipeline[-1].predict_proba(features)[0]
        best = probabilities.argmax()
        confidence = float(probabilities[best])
        if confidence < MIN_CONFIDENCE:
            return FALLBACK, round(confidence, 3)
        return str(self.pipeline.classes_[best]), round(confidence, 3)


@lru_cache(maxsize=4)
def _trained_from(path: Path) -> ExpenseCategorizer:
    return ExpenseCategorizer(*load_seed(path))
