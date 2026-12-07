"""Réseau scikit-learn à pondération recalculée sur chaque sous-ensemble d'apprentissage."""

from sklearn.neural_network import MLPClassifier
from sklearn.utils.class_weight import compute_sample_weight


class MLPPondere(MLPClassifier):
    """Le MLP scikit-learn accepte des poids d'observations dans fit."""

    def fit(self, X, y):
        return super().fit(X, y, sample_weight=compute_sample_weight("balanced", y))
