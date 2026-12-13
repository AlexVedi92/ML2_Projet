"""Étape 1 du pipeline : chargement, nettoyage reproductible et découpage sans fuite."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold

logger = logging.getLogger("eve.training.cleaning")

SEED = 42
AGE_UNIVERS_GYR = 13.8
SEUIL_DENSITE = 3.0
SEUIL_MODALITE_RARE = 0.01

FEATURES_APP: list[str] = [
    "planete_rayon_terre",
    "planete_masse_terre",
    "planete_flux_recu_terre",
    "etoile_temperature_k",
]

FEATURES_NUM_ETENDU: list[str] = [
    *FEATURES_APP,
    "planete_demi_grand_axe_ua",
    "planete_excentricite",
    "etoile_masse_soleil",
    "etoile_rayon_soleil",
    "etoile_luminosite_soleil",
    "etoile_metallicite_dex",
    "etoile_age_gyr",
]

FEATURES_CAT_ETENDU: list[str] = [
    "etoile_type_spectral",
    "masse_origine",
]

FEATURES_INDICATEURS_ETENDU: list[str] = [
    "masse_est_une_borne",
    "excentricite_est_une_borne",
    "age_est_une_borne",
]

FEATURES_ETENDU: list[str] = [
    *FEATURES_NUM_ETENDU,
    *FEATURES_CAT_ETENDU,
    *FEATURES_INDICATEURS_ETENDU,
]

FEATURES_A_TESTER: list[str] = [
    "planete_periode_jours",
    "planete_densite_terre",
    "planete_gravite_terre",
    "planete_vitesse_liberation_terre",
    "planete_temp_equilibre_k",
    "methode_detection",
]

ORIGINE_MASSE: dict[str, str] = {
    "Mass": "mesuree",
    "M-R relationship": "estimee_depuis_rayon",
    "Msini": "minimale_msini",
    "Msin(i)/sin(i)": "msini_corrigee_inclinaison",
}

HABITABILITY_LABELS: dict[int, str] = {
    0: "0 - Non retenue HWC",
    1: "1 - Candidate HWC (prudente)",
    2: "2 - Candidate HWC (optimiste)",
}

_IDS_SRC = ["P_NAME", "S_NAME"]
_TARGET_SRC = "P_HABITABLE"
_NUM_SRC = [
    "P_RADIUS",
    "P_MASS",
    "P_DENSITY",
    "P_GRAVITY",
    "P_ESCAPE",
    "P_PERIOD",
    "P_SEMI_MAJOR_AXIS",
    "P_ECCENTRICITY",
    "P_FLUX",
    "P_TEMP_EQUIL",
    "S_MASS",
    "S_RADIUS",
    "S_TEMPERATURE",
    "S_LUMINOSITY",
    "S_METALLICITY",
    "S_AGE",
]
_CAT_SRC = ["S_TYPE_TEMP", "P_DETECTION", "P_MASS_ORIGIN"]
_FLAGS_SRC = ["P_MASS_LIMIT", "P_ECCENTRICITY_LIMIT", "S_AGE_LIMIT"]
_CORE_SRC = ["P_RADIUS", "P_MASS", "P_FLUX", "S_TEMPERATURE"]

_STRICTEMENT_POSITIVES_SRC = [
    "P_RADIUS",
    "P_MASS",
    "P_DENSITY",
    "P_GRAVITY",
    "P_ESCAPE",
    "P_PERIOD",
    "P_SEMI_MAJOR_AXIS",
    "P_FLUX",
    "P_TEMP_EQUIL",
    "S_MASS",
    "S_RADIUS",
    "S_TEMPERATURE",
    "S_LUMINOSITY",
]

_DICTIONNAIRE: list[tuple[str, str]] = [
    ("P_NAME", "planete_nom"),
    ("S_NAME", "etoile_nom"),
    ("P_HABITABLE", "habitabilite_classe"),
    ("EST_HABITABLE", "est_habitable"),
    ("HABITABILITE_LIBELLE", "habitabilite_libelle"),
    ("P_RADIUS", "planete_rayon_terre"),
    ("P_MASS", "planete_masse_terre"),
    ("P_DENSITY", "planete_densite_terre"),
    ("P_GRAVITY", "planete_gravite_terre"),
    ("P_ESCAPE", "planete_vitesse_liberation_terre"),
    ("P_PERIOD", "planete_periode_jours"),
    ("P_SEMI_MAJOR_AXIS", "planete_demi_grand_axe_ua"),
    ("P_ECCENTRICITY", "planete_excentricite"),
    ("P_FLUX", "planete_flux_recu_terre"),
    ("P_TEMP_EQUIL", "planete_temp_equilibre_k"),
    ("S_MASS", "etoile_masse_soleil"),
    ("S_RADIUS", "etoile_rayon_soleil"),
    ("S_TEMPERATURE", "etoile_temperature_k"),
    ("S_LUMINOSITY", "etoile_luminosite_soleil"),
    ("S_METALLICITY", "etoile_metallicite_dex"),
    ("S_AGE", "etoile_age_gyr"),
    ("S_TYPE_TEMP", "etoile_type_spectral"),
    ("P_DETECTION", "methode_detection"),
    ("P_MASS_ORIGIN", "masse_origine"),
    ("P_MASS_LIMIT", "masse_est_une_borne"),
    ("P_ECCENTRICITY_LIMIT", "excentricite_est_une_borne"),
    ("S_AGE_LIMIT", "age_est_une_borne"),
    ("DENSITE_ELEVEE", "densite_elevee"),
]

RENOMMAGE: dict[str, str] = {src: dst for src, dst in _DICTIONNAIRE}
_ORDRE_COLONNES_EVE: list[str] = [dst for _, dst in _DICTIONNAIRE]

_STRICTEMENT_POSITIVES_EVE: list[str] = [RENOMMAGE[c] for c in _STRICTEMENT_POSITIVES_SRC]
_NUM_EVE: list[str] = [RENOMMAGE[c] for c in _NUM_SRC]
_CAT_EVE: list[str] = [RENOMMAGE[c] for c in _CAT_SRC]
_FLAGS_EVE: list[str] = [RENOMMAGE[c] for c in _FLAGS_SRC]


def load_dataset(dataset_path: Path) -> pd.DataFrame:
    """Charge un jeu de données .csv ou .parquet."""
    path = Path(dataset_path)
    suffix = path.suffix.lower()
    if suffix == ".csv":
        return pd.read_csv(path)
    if suffix == ".parquet":
        return pd.read_parquet(path)
    raise ValueError(f"Format de jeu de données non supporté : '{suffix}' (.csv ou .parquet attendu).")


def _clean_text_series(series: pd.Series, *, empty_to_nan: bool) -> pd.Series:
    def _clean(val: Any) -> Any:
        if isinstance(val, str):
            stripped = val.strip()
            if empty_to_nan and stripped == "":
                return np.nan
            return stripped
        return val

    return series.astype("object").map(_clean)


def _apply_physical_bounds(
    df: pd.DataFrame,
    *,
    strictly_positive_cols: list[str],
    ecc_col: str,
    age_col: str,
    star_col: str,
    metal_col: str,
) -> int:
    replaced = 0
    for col in strictly_positive_cols:
        if col not in df.columns:
            continue
        mask = df[col] <= 0
        count = int(mask.sum())
        if count:
            replaced += count
            df.loc[mask, col] = np.nan

    if ecc_col in df.columns:
        mask = (df[ecc_col] < 0) | (df[ecc_col] >= 1)
        count = int(mask.sum())
        if count:
            replaced += count
            df.loc[mask, ecc_col] = np.nan

    if age_col in df.columns:
        mask = (df[age_col] < 0) | (df[age_col] > AGE_UNIVERS_GYR)
        count = int(mask.sum())
        if count:
            replaced += count
            df.loc[mask, age_col] = np.nan

    if star_col in df.columns and metal_col in df.columns:
        mask = df[star_col].eq("TOI-1408") & df[metal_col].eq(7.79)
        count = int(mask.sum())
        if count:
            replaced += count
            df.loc[mask, metal_col] = np.nan

    return replaced


def _clean_raw_hwc(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    required = _IDS_SRC + [_TARGET_SRC] + _NUM_SRC + _CAT_SRC + _FLAGS_SRC
    missing = [col for col in required if col not in df.columns]
    if missing:
        raise ValueError(
            f"Colonnes obligatoires HWC absentes du fichier : {missing}. "
            "Vérifiez que le fichier correspond au catalogue complet."
        )

    df_c = df[required].copy()
    for col in _NUM_SRC + _FLAGS_SRC:
        df_c[col] = pd.to_numeric(df_c[col], errors="coerce")

    df_c["P_NAME"] = _clean_text_series(df_c["P_NAME"], empty_to_nan=False)
    df_c["S_NAME"] = _clean_text_series(df_c["S_NAME"], empty_to_nan=True)
    for col in _CAT_SRC:
        df_c[col] = _clean_text_series(df_c[col], empty_to_nan=True)

    missing_star = df_c["S_NAME"].isna()
    if missing_star.any():
        df_c.loc[missing_star, "S_NAME"] = (
            df_c.loc[missing_star, "P_NAME"].astype(str).str.rsplit(" ", n=1).str[0]
        )

    replaced = _apply_physical_bounds(
        df_c,
        strictly_positive_cols=_STRICTEMENT_POSITIVES_SRC,
        ecc_col="P_ECCENTRICITY",
        age_col="S_AGE",
        star_col="S_NAME",
        metal_col="S_METALLICITY",
    )

    df_c["P_MASS_ORIGIN"] = df_c["P_MASS_ORIGIN"].map(lambda v: ORIGINE_MASSE.get(v, v))

    for col in _FLAGS_SRC:
        df_c[col] = df_c[col].astype("Int8").abs()
    df_c["DENSITE_ELEVEE"] = (df_c["P_DENSITY"] > SEUIL_DENSITE).astype("Int8")
    df_c.loc[df_c["P_DENSITY"].isna(), "DENSITE_ELEVEE"] = pd.NA

    target_vals = pd.to_numeric(df_c[_TARGET_SRC], errors="coerce")
    if target_vals.isna().any() or not target_vals.isin([0, 1, 2]).all():
        raise ValueError("P_HABITABLE doit contenir uniquement les classes 0, 1 et 2 sans valeur manquante.")
    df_c[_TARGET_SRC] = target_vals.astype(int)
    df_c["EST_HABITABLE"] = (df_c[_TARGET_SRC] > 0).astype(int)
    df_c["HABITABILITE_LIBELLE"] = df_c[_TARGET_SRC].map(HABITABILITY_LABELS)

    mask_incomplete = df_c[_CORE_SRC].isna().any(axis=1)
    df_core = df_c.loc[~mask_incomplete].reset_index(drop=True)

    df_clean = df_core.rename(columns=RENOMMAGE)[_ORDRE_COLONNES_EVE]
    stats = {
        "format": "raw_hwc",
        "rows_raw": int(len(df)),
        "rows_clean": int(len(df_clean)),
        "rows_dropped": int(len(df) - len(df_clean)),
        "positives_clean": int(df_clean["est_habitable"].sum()),
        "impossible_values_replaced": int(replaced),
    }
    return df_clean, stats


def _clean_eve_format(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    has_target = "est_habitable" in df.columns or "habitabilite_classe" in df.columns
    if not has_target:
        raise ValueError("Le jeu EVE doit contenir 'est_habitable' ou 'habitabilite_classe'.")

    missing_app = [col for col in FEATURES_APP if col not in df.columns]
    if missing_app:
        raise ValueError(f"Variables cœur absentes du jeu EVE : {missing_app}.")

    df_c = df.copy()
    for col in _NUM_EVE + _FLAGS_EVE:
        if col in df_c.columns:
            df_c[col] = pd.to_numeric(df_c[col], errors="coerce")

    if "planete_nom" not in df_c.columns:
        df_c["planete_nom"] = [f"Planete_{i}" for i in range(len(df_c))]
    else:
        df_c["planete_nom"] = _clean_text_series(df_c["planete_nom"], empty_to_nan=False)

    if "etoile_nom" not in df_c.columns:
        df_c["etoile_nom"] = np.nan
    else:
        df_c["etoile_nom"] = _clean_text_series(df_c["etoile_nom"], empty_to_nan=True)

    for col in _CAT_EVE:
        if col in df_c.columns:
            df_c[col] = _clean_text_series(df_c[col], empty_to_nan=True)

    missing_star = df_c["etoile_nom"].isna()
    if missing_star.any():
        df_c.loc[missing_star, "etoile_nom"] = (
            df_c.loc[missing_star, "planete_nom"].astype(str).str.rsplit(" ", n=1).str[0]
        )

    replaced = _apply_physical_bounds(
        df_c,
        strictly_positive_cols=_STRICTEMENT_POSITIVES_EVE,
        ecc_col="planete_excentricite",
        age_col="etoile_age_gyr",
        star_col="etoile_nom",
        metal_col="etoile_metallicite_dex",
    )

    if "masse_origine" in df_c.columns:
        df_c["masse_origine"] = df_c["masse_origine"].map(lambda v: ORIGINE_MASSE.get(v, v))

    for col in _FLAGS_EVE:
        if col in df_c.columns:
            df_c[col] = df_c[col].astype("Int8").abs()

    if "planete_densite_terre" in df_c.columns:
        df_c["densite_elevee"] = (df_c["planete_densite_terre"] > SEUIL_DENSITE).astype("Int8")
        df_c.loc[df_c["planete_densite_terre"].isna(), "densite_elevee"] = pd.NA

    if "habitabilite_classe" in df_c.columns:
        cls_vals = pd.to_numeric(df_c["habitabilite_classe"], errors="coerce")
        if cls_vals.isna().any() or not cls_vals.isin([0, 1, 2]).all():
            raise ValueError("habitabilite_classe doit contenir uniquement 0, 1 ou 2.")
        df_c["habitabilite_classe"] = cls_vals.astype(int)
        if "est_habitable" not in df_c.columns:
            df_c["est_habitable"] = (df_c["habitabilite_classe"] > 0).astype(int)
        if "habitabilite_libelle" not in df_c.columns:
            df_c["habitabilite_libelle"] = df_c["habitabilite_classe"].map(HABITABILITY_LABELS)
    if "est_habitable" in df_c.columns:
        bin_vals = pd.to_numeric(df_c["est_habitable"], errors="coerce")
        if bin_vals.isna().any() or not bin_vals.isin([0, 1]).all():
            raise ValueError("est_habitable doit contenir uniquement 0 ou 1.")
        df_c["est_habitable"] = bin_vals.astype(int)
        if "habitabilite_classe" not in df_c.columns:
            df_c["habitabilite_classe"] = df_c["est_habitable"]
        if "habitabilite_libelle" not in df_c.columns:
            df_c["habitabilite_libelle"] = df_c["habitabilite_classe"].map(HABITABILITY_LABELS)

    for col in _ORDRE_COLONNES_EVE:
        if col not in df_c.columns:
            df_c[col] = np.nan

    mask_incomplete = df_c[[*FEATURES_APP, "est_habitable"]].isna().any(axis=1)
    df_clean = df_c.loc[~mask_incomplete, _ORDRE_COLONNES_EVE].reset_index(drop=True)

    stats = {
        "format": "eve_normalized",
        "rows_raw": int(len(df)),
        "rows_clean": int(len(df_clean)),
        "rows_dropped": int(len(df) - len(df_clean)),
        "positives_clean": int(df_clean["est_habitable"].sum()),
        "impossible_values_replaced": int(replaced),
    }
    return df_clean, stats


def clean_dataset(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Nettoie un catalogue brut HWC ou déjà renommé selon les règles du notebook 03."""
    if "P_HABITABLE" in df.columns and "P_RADIUS" in df.columns:
        df_clean, stats = _clean_raw_hwc(df)
    elif "planete_rayon_terre" in df.columns and (
        "est_habitable" in df.columns or "habitabilite_classe" in df.columns
    ):
        df_clean, stats = _clean_eve_format(df)
    else:
        raise ValueError(
            "Schéma de données non reconnu. Fournissez le catalogue HWC brut (P_HABITABLE, P_RADIUS, ...) "
            "ou un jeu normalisé EVE (est_habitable, planete_rayon_terre, ...)."
        )

    logger.info(
        "[1/3 Cleaning] %d -> %d lignes conservées (%d exclues, %d positifs, %d valeurs impossibles -> NaN)",
        stats["rows_raw"],
        stats["rows_clean"],
        stats["rows_dropped"],
        stats["positives_clean"],
        stats["impossible_values_replaced"],
    )
    return df_clean, stats


def prepare_modeling_splits(
    df_clean: pd.DataFrame,
    *,
    seed: int = SEED,
    n_splits: int = 5,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Découpe train/test et génère les plis StratifiedGroupKFold groupés par étoile (notebook 04)."""
    if df_clean["etoile_nom"].isna().any():
        raise ValueError("La colonne 'etoile_nom' ne doit pas contenir de valeurs manquantes.")
    if set(df_clean["est_habitable"].unique()) != {0, 1}:
        raise ValueError("Le jeu nettoyé doit contenir les deux classes (0 et 1) dans 'est_habitable'.")

    strat_col = "est_habitable"
    if "habitabilite_classe" in df_clean.columns and set(df_clean["habitabilite_classe"].unique()) == {0, 1, 2}:
        stars_per_class = df_clean.groupby("habitabilite_classe")["etoile_nom"].nunique()
        if (stars_per_class >= n_splits).all():
            strat_col = "habitabilite_classe"

    splitter = StratifiedGroupKFold(n_splits=n_splits, shuffle=True, random_state=seed)
    idx_train, idx_test = next(splitter.split(df_clean, df_clean[strat_col], df_clean["etoile_nom"]))

    train_df = df_clean.iloc[idx_train].reset_index(drop=True)
    test_df = df_clean.iloc[idx_test].reset_index(drop=True)

    shared_stars = set(train_df["etoile_nom"]) & set(test_df["etoile_nom"])
    if shared_stars:
        raise ValueError(f"Fuite détectée : étoiles présentes dans train et test ({sorted(shared_stars)[:5]}).")
    if set(train_df["est_habitable"].unique()) != {0, 1} or set(test_df["est_habitable"].unique()) != {0, 1}:
        raise ValueError("Train et test doivent chacun contenir les deux classes (0 et 1).")

    cv_strat_col = strat_col
    if cv_strat_col == "habitabilite_classe":
        train_stars_per_cls = train_df.groupby("habitabilite_classe")["etoile_nom"].nunique()
        if (train_stars_per_cls < n_splits).any() or set(train_df["habitabilite_classe"].unique()) != {0, 1, 2}:
            cv_strat_col = "est_habitable"

    cv_splitter = StratifiedGroupKFold(n_splits=n_splits, shuffle=True, random_state=seed)
    fold = np.full(len(train_df), -1, dtype=int)
    for k, (_, idx_val) in enumerate(
        cv_splitter.split(train_df, train_df[cv_strat_col], train_df["etoile_nom"])
    ):
        fold[idx_val] = k
    if (fold < 0).any():
        raise ValueError("Des lignes du jeu d'entraînement n'ont reçu aucun pli.")
    train_df["fold"] = fold

    if not train_df.groupby("etoile_nom")["fold"].nunique().eq(1).all():
        raise ValueError("Une étoile apparaît dans plusieurs plis de validation.")

    config: dict[str, Any] = {
        "graine": seed,
        "cible_binaire": "est_habitable",
        "cible_classes": "habitabilite_classe",
        "colonne_groupe": "etoile_nom",
        "colonne_fold": "fold",
        "n_folds": n_splits,
        "features_app": list(FEATURES_APP),
        "features_etendu": list(FEATURES_ETENDU),
        "features_numeriques_etendu": list(FEATURES_NUM_ETENDU),
        "features_categorielles_etendu": list(FEATURES_CAT_ETENDU),
        "features_indicateurs_etendu": list(FEATURES_INDICATEURS_ETENDU),
        "features_a_tester": list(FEATURES_A_TESTER),
        "colonne_qualite": ["densite_elevee"],
        "seuil_modalite_rare": SEUIL_MODALITE_RARE,
        "tailles": {"train": int(len(train_df)), "test": int(len(test_df))},
        "positifs": {
            "train": int(train_df["est_habitable"].sum()),
            "test": int(test_df["est_habitable"].sum()),
        },
    }

    logger.info(
        "[1/3 Cleaning] Découpage prêt : train=%d (%d pos), test=%d (%d pos), %d plis par étoile",
        len(train_df),
        config["positifs"]["train"],
        len(test_df),
        config["positifs"]["test"],
        n_splits,
    )
    return train_df, test_df, config
