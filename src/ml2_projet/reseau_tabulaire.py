"""Classifieur binaire PyTorch pour des entrées tabulaires déjà transformées."""

import math

import numpy as np
from sklearn.base import BaseEstimator, ClassifierMixin
from sklearn.utils.multiclass import check_classification_targets
from sklearn.utils.validation import check_is_fitted, validate_data
from threadpoolctl import threadpool_limits


class ReseauTabulaire(ClassifierMixin, BaseEstimator):
    """MLP CPU avec BatchNorm, Dropout et une perte pondérée à chaque fit."""

    def __init__(self, hidden_sizes=(48, 24), dropout=0.15, epochs=48,
                 batch_size=128, learning_rate=0.002, weight_decay=0.001,
                 random_state=42):
        self.hidden_sizes = hidden_sizes
        self.dropout = dropout
        self.epochs = epochs
        self.batch_size = batch_size
        self.learning_rate = learning_rate
        self.weight_decay = weight_decay
        self.random_state = random_state

    def fit(self, X, y):
        import torch
        from torch import nn

        X, y = validate_data(self, X, y, dtype=np.float32)
        check_classification_targets(y)
        self.classes_, encoded = np.unique(y, return_inverse=True)
        if len(self.classes_) != 2 or self.batch_size < 2:
            raise ValueError("Le réseau demande deux classes et des lots d'au moins deux lignes.")
        features = torch.from_numpy(np.ascontiguousarray(X))
        target = torch.tensor(encoded, dtype=torch.float32)
        negatives, positives = np.bincount(encoded)
        self.pos_weight_ = float(negatives / positives)
        # Des lots de tailles voisines évitent un dernier lot d'une seule ligne pour BatchNorm.
        n_batches = min(math.ceil(len(y) / self.batch_size), len(y) // 2)
        with threadpool_limits(limits=1), torch.random.fork_rng(devices=[]):
            torch.manual_seed(self.random_state)
            layers = []
            width = self.n_features_in_
            for next_width in self.hidden_sizes:
                layers.extend([nn.Linear(width, next_width), nn.BatchNorm1d(next_width),
                               nn.ReLU(), nn.Dropout(self.dropout)])
                width = next_width
            self.network_ = nn.Sequential(*layers, nn.Linear(width, 1))
            loss_fn = nn.BCEWithLogitsLoss(pos_weight=torch.tensor(self.pos_weight_))
            optimizer = torch.optim.AdamW(self.network_.parameters(), lr=self.learning_rate,
                                          weight_decay=self.weight_decay)
            self.network_.train()
            for _ in range(self.epochs):
                for indices in torch.randperm(len(y)).tensor_split(n_batches):
                    optimizer.zero_grad()
                    logits = self.network_(features[indices]).squeeze(1)
                    loss_fn(logits, target[indices]).backward()
                    optimizer.step()
            self.network_.eval()
        return self

    def predict_proba(self, X):
        import torch

        check_is_fitted(self, "network_")
        X = validate_data(self, X, reset=False, dtype=np.float32)
        with torch.inference_mode():
            positive = self.network_(torch.from_numpy(np.ascontiguousarray(X))).squeeze(1).sigmoid().numpy()
        return np.column_stack((1 - positive, positive))

    def predict(self, X):
        return self.classes_[(self.predict_proba(X)[:, 1] >= 0.5).astype(int)]
