"""Étape 2 du pipeline : entraînement, validation croisée par étoile et calibration du seuil."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
from sklearn.pipeline import Pipeline
from threadpoolctl import threadpool_limits

from ml2_projet.modeles import catalogue, construire_pipeline
from ml2_projet.modelisation import metriques, scores_positifs
from ml2_projet.selection import seuil_f1

logger = logging.getLogger("eve.training.training")


@dataclass(frozen=True)
class TrainingResult:
    """Résultat complet d'un entraînement reproductible avant validation et promotion."""

    model_id: str
    model_label: str
    family: str
    feature_set: str
    transformation: str
    expected_columns: list[str]
    decision_threshold: float
    pipeline: Pipeline
    metrics: dict[str, float]
    hyperparameters: dict[str, Any]


def train_and_evaluate(
    train_df: pd.DataFrame,
    test_df: pd.DataFrame,
    config: dict[str, Any],
    *,
    model_id: str,
) -> TrainingResult:
    """Exécute la CV par étoile, calibre le seuil OOF et entraîne la pipeline finale."""
    essais = catalogue(config)
    if model_id not in essais:
        available = ", ".join(sorted(essais))
        raise ValueError(f"Variante de modèle inconnue : '{model_id}'. Disponibles : {available}.")

    essai = essais[model_id]
    colonnes = list(config["features_" + essai.variables])
    cible = config["cible_binaire"]
    colonne_fold = config["colonne_fold"]

    X_train = train_df[colonnes]
    y_train = train_df[cible].to_numpy(dtype=int)
    plis = train_df[colonne_fold].to_numpy()

    oof_scores = np.full(len(y_train), np.nan, dtype=float)
    seuil_ref = 0.5 if hasattr(essai.estimateur, "predict_proba") else 0.0
    ap_par_pli: list[float] = []

    with threadpool_limits(limits=1):
        for pli in np.unique(plis):
            val_mask = plis == pli
            cv_pipeline = construire_pipeline(essai, config)
            cv_pipeline.fit(X_train.loc[~val_mask], y_train[~val_mask])
            fold_scores = scores_positifs(cv_pipeline, X_train.loc[val_mask])
            oof_scores[val_mask] = fold_scores
            fold_metrics = metriques(y_train[val_mask], fold_scores, seuil_ref)
            ap_par_pli.append(float(fold_metrics["ap"]))

        if not np.isfinite(oof_scores).all():
            raise ValueError(f"Scores OOF incomplets ou non finis pour '{model_id}'.")

        decision_threshold = float(seuil_f1(y_train, oof_scores))
        oof_metrics = metriques(y_train, oof_scores, decision_threshold)

        final_pipeline = construire_pipeline(essai, config, seuil=decision_threshold)
        final_pipeline.fit(X_train, y_train)

        X_test = test_df[colonnes]
        y_test = test_df[cible].to_numpy(dtype=int)
        test_scores = scores_positifs(final_pipeline, X_test)
        test_metrics = metriques(y_test, test_scores, decision_threshold)

    ap_cv_moyenne = float(np.mean(ap_par_pli))
    ap_cv_ecart_type = float(np.std(ap_par_pli))

    metrics = {
        "ap": ap_cv_moyenne,
        "ap_cv_std": ap_cv_ecart_type,
        "ap_oof": float(oof_metrics["ap"]),
        "f1": float(oof_metrics["f1"]),
        "roc_auc": float(oof_metrics["roc_auc"]),
        "precision": float(oof_metrics["precision"]),
        "recall": float(oof_metrics["rappel"]),
        "test_ap": float(test_metrics["ap"]),
        "test_f1": float(test_metrics["f1"]),
        "test_roc_auc": float(test_metrics["roc_auc"]),
        "test_precision": float(test_metrics["precision"]),
        "test_recall": float(test_metrics["rappel"]),
    }

    hyperparameters = essai.estimateur.get_params(deep=False)
    logger.info(
        "[2/3 Training] model_id=%s (%s) ap_cv=%.4f±%.4f f1_oof=%.4f seuil=%.4f test_ap=%.4f",
        model_id,
        essai.variables,
        ap_cv_moyenne,
        ap_cv_ecart_type,
        metrics["f1"],
        decision_threshold,
        metrics["test_ap"],
    )
    return TrainingResult(
        model_id=model_id,
        model_label=essai.nom,
        family=essai.famille,
        feature_set=essai.variables,
        transformation=essai.transformation,
        expected_columns=colonnes,
        decision_threshold=decision_threshold,
        pipeline=final_pipeline,
        metrics=metrics,
        hyperparameters=hyperparameters,
    )
