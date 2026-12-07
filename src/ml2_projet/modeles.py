"""Catalogue des essais et construction des pipelines utilisés dans les notebooks EVE."""

import numpy as np
from sklearn.base import clone
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import ExtraTreesClassifier, HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression, SGDClassifier
from sklearn.model_selection import FixedThresholdClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, PolynomialFeatures, StandardScaler
from sklearn.svm import LinearSVC
from sklearn.tree import DecisionTreeClassifier

from .essai import Essai
from .mlp_pondere import MLPPondere
from .reseau_tabulaire import ReseauTabulaire


def catalogue(cfg):
    seed = cfg["graine"]
    essais = {}

    def ajouter(identifiant, nom, famille, variables, transformation, estimateur):
        essais[identifiant] = Essai(identifiant, nom, famille, variables, transformation, estimateur)

    def lineaire(identifiant, nom, transformation, modele, variables="app"):
        ajouter(identifiant, nom, "lineaires", variables, transformation, modele)

    poids = dict(class_weight="balanced", random_state=seed)
    l2 = LogisticRegression(C=1.0, max_iter=1500, **poids)
    lineaire("dummy", "Référence naïve", "brut", DummyClassifier(strategy="prior"))
    lineaire("logit_l2_std", "Logistique L2 · standard", "standard", l2)
    lineaire("logit_l2_quad", "Logistique L2 · quadratique", "quadratique", l2)
    lineaire("logit_l2_etendu", "Logistique L2 · étendu", "asinh", l2, "etendu")
    lineaire("logit_l1", "Logistique L1", "quadratique", LogisticRegression(
        solver="liblinear", l1_ratio=1.0, C=0.5, max_iter=2000, **poids))
    lineaire("logit_elasticnet", "Logistique Elastic Net", "quadratique", LogisticRegression(
        solver="saga", l1_ratio=0.5, C=0.15, tol=0.001, max_iter=3500, **poids))
    lineaire("sgd_log", "SGD logistique", "quadratique", SGDClassifier(
        loss="log_loss", alpha=0.005, average=True, max_iter=2000, **poids))
    lineaire("svc_lineaire", "SVM linéaire", "quadratique",
             LinearSVC(C=0.1, dual=False, max_iter=5000, **poids))

    def arbre(identifiant, nom, modele, variables="app"):
        ajouter(identifiant, nom, "arbres", variables, "brut", modele)

    foret = dict(n_estimators=300, n_jobs=4, random_state=seed)
    rf = RandomForestClassifier(class_weight="balanced", **foret)
    extra = ExtraTreesClassifier(class_weight="balanced", **foret)
    hist = HistGradientBoostingClassifier(max_iter=140, max_leaf_nodes=15, min_samples_leaf=10,
                                          l2_regularization=1.0, early_stopping=False, **poids)
    arbre("arbre", "Arbre de décision", DecisionTreeClassifier(max_depth=7, min_samples_leaf=4, **poids))
    arbre("rf", "Forêt aléatoire · équilibrée", rf)
    arbre("rf_sans_poids", "Forêt aléatoire · sans poids", RandomForestClassifier(**foret))
    arbre("rf_etendu", "Forêt aléatoire · étendu", rf, "etendu")
    arbre("extra", "Extra Trees", extra)
    arbre("extra_etendu", "Extra Trees · étendu", extra, "etendu")
    arbre("hist", "Gradient boosting", hist)
    arbre("hist_etendu", "Gradient boosting · étendu", hist, "etendu")

    mlp = MLPPondere(hidden_layer_sizes=(48, 24), batch_size=128, alpha=0.002,
                     learning_rate_init=0.002, max_iter=220, tol=0.0005,
                     n_iter_no_change=18, early_stopping=False, random_state=seed)
    reseau = ReseauTabulaire(random_state=seed)
    for identifiant, nom, modele in [("mlp", "MLP scikit-learn", mlp),
                                     ("torch", "MLP BatchNorm + Dropout", reseau)]:
        ajouter(identifiant, nom, "neurones", "app", "asinh", modele)
        ajouter(identifiant + "_etendu", nom + " · étendu", "neurones", "etendu", "asinh", modele)
    return essais


def construire_pipeline(essai, cfg, seuil=None):
    colonnes = cfg["features_" + essai.variables]
    categories = [c for c in colonnes if c in cfg["features_categorielles_etendu"]]
    indicateurs = [c for c in colonnes if c in cfg["features_indicateurs_etendu"]]
    numeriques = [c for c in colonnes if c not in categories + indicateurs]
    etapes = [("imputation", SimpleImputer(strategy="median", keep_empty_features=True))]
    if essai.transformation in {"asinh", "quadratique"}:
        etapes.append(("asinh", FunctionTransformer(np.arcsinh, feature_names_out="one-to-one")))
    if essai.transformation != "brut":
        etapes.append(("standardisation", StandardScaler()))
    if essai.transformation == "quadratique":
        etapes.extend([("interactions", PolynomialFeatures(degree=2, include_bias=False)),
                       ("standardisation_interactions", StandardScaler())])
    categoriel = Pipeline([
        ("imputation", SimpleImputer(strategy="constant", fill_value="__manquant__", keep_empty_features=True)),
        ("encodage", OneHotEncoder(handle_unknown="infrequent_if_exist", sparse_output=False,
                                  min_frequency=cfg["seuil_modalite_rare"])),
    ])
    pretraitement = ColumnTransformer([
        ("numeriques", Pipeline(etapes), numeriques),
        ("categories", categoriel, categories),
        ("indicateurs", SimpleImputer(strategy="most_frequent", keep_empty_features=True), indicateurs),
    ], sparse_threshold=0)
    modele = clone(essai.estimateur)
    if seuil is not None:
        modele = FixedThresholdClassifier(modele, threshold=float(seuil), pos_label=1)
    return Pipeline([("pretraitement", pretraitement), ("modele", modele)])
