"""Pipeline d'entraînement en trois étapes (cleaning, training, validation) + MLflow."""

from .cleaning import (
    FEATURES_APP,
    FEATURES_ETENDU,
    clean_dataset,
    load_dataset,
    prepare_modeling_splits,
)
from .history import list_training_history
from .runner import MLflowTrainingRunner
from .training import TrainingResult, train_and_evaluate
from .validation import evaluate_promotion_decision, validate_and_promote

__all__ = [
    "FEATURES_APP",
    "FEATURES_ETENDU",
    "MLflowTrainingRunner",
    "TrainingResult",
    "clean_dataset",
    "evaluate_promotion_decision",
    "load_dataset",
    "list_training_history",
    "prepare_modeling_splits",
    "train_and_evaluate",
    "validate_and_promote",
]
