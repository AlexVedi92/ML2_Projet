"""Données, validation sur les plis du notebook 04 et résultats hors pli (OOF)."""

import hashlib
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, confusion_matrix, roc_auc_score
from threadpoolctl import threadpool_limits

from . import essai, etude, mlp_pondere, modeles, reseau_tabulaire
from .etude import Etude
from .modeles import catalogue, construire_pipeline


def empreinte_fichier(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def ecrire_fichier(path, contenu):
    """Un lecteur voit soit l'ancienne version, soit le fichier complet."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temporaire = Path(stream.name)
    try:
        temporaire.write_bytes(contenu)
        temporaire.replace(path)
    finally:
        temporaire.unlink(missing_ok=True)


def ecrire_json(path, objet):
    texte = json.dumps(objet, ensure_ascii=False, indent=2, allow_nan=False)
    ecrire_fichier(path, (texte + "\n").encode("utf-8"))


def charger_etude(racine=None):
    if racine is None:
        depart = Path.cwd().resolve()
        racine = next((p for p in (depart, *depart.parents) if (p / "uv.lock").is_file()), None)
        if racine is None:
            raise FileNotFoundError("Lancer le notebook depuis le projet ML2 ou préciser sa racine.")
    racine = Path(racine).resolve()
    dossier = racine / "ressources" / "processed"
    config_path, train_path = dossier / "config_modelisation.json", dossier / "train.parquet"
    cfg = json.loads(config_path.read_bytes())
    train = pd.read_parquet(train_path).reset_index(drop=True)
    cible, groupe, pli = cfg["cible_binaire"], cfg["colonne_groupe"], cfg["colonne_fold"]
    reserves = {cible, groupe, pli, cfg["cible_classes"], "habitabilite_libelle", "planete_nom"}
    for jeu in ("app", "etendu"):
        colonnes = cfg["features_" + jeu]
        if not colonnes or len(colonnes) != len(set(colonnes)) or reserves.intersection(colonnes):
            raise ValueError(f"Sélection de variables invalide pour {jeu}.")
        if set(colonnes).difference(train.columns):
            raise ValueError(f"Colonnes du jeu {jeu} absentes du train.")
    if train[[cible, groupe, pli]].isna().any().any() or set(train[cible].unique()) != {0, 1}:
        raise ValueError("La cible doit être binaire et les groupes et plis doivent être renseignés.")
    if not train.groupby(groupe)[pli].nunique().eq(1).all():
        raise ValueError("Une étoile apparaît dans plusieurs plis.")
    classes_par_pli = train.groupby(pli)[cible].nunique()
    if len(classes_par_pli) != cfg["n_folds"] or not classes_par_pli.eq(2).all():
        raise ValueError("Chaque pli fourni par le notebook 04 doit contenir les deux classes.")
    if len(train) != cfg["tailles"]["train"] or int(train[cible].sum()) != cfg["positifs"]["train"]:
        raise ValueError("Le train et la configuration proviennent de préparations différentes.")
    modules_apprentissage = (modeles, essai, etude, mlp_pondere, reseau_tabulaire)
    fichiers = [config_path, train_path, racine / "uv.lock", __file__, *(m.__file__ for m in modules_apprentissage)]
    signature = hashlib.sha256("".join(empreinte_fichier(p) for p in fichiers).encode()).hexdigest()
    return Etude(racine, cfg, train, signature)


def scores_positifs(pipeline, X):
    if hasattr(pipeline, "predict_proba"):
        indice = list(pipeline.classes_).index(1)
        valeurs = pipeline.predict_proba(X)[:, indice]
    else:
        valeurs = pipeline.decision_function(X)
    valeurs = np.asarray(valeurs, dtype=float)
    if valeurs.ndim != 1 or not np.isfinite(valeurs).all():
        raise ValueError("Le modèle doit fournir un score fini par planète.")
    return valeurs


def metriques(y, scores, seuil):
    tn, fp, fn, tp = map(int, confusion_matrix(y, scores >= seuil, labels=[0, 1]).ravel())
    return {
        "ap": float(average_precision_score(y, scores)), "roc_auc": float(roc_auc_score(y, scores)),
        "rappel": tp / (tp + fn) if tp + fn else 0.0,
        "precision": tp / (tp + fp) if tp + fp else 0.0,
        "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0.0,
        "tp": tp, "fn": fn, "fp": fp, "tn": tn,
    }


def evaluer_famille(etude, famille):
    """Chaque ligne reçoit exactement un score produit sans les planètes de son étoile."""
    cfg, y, plis = etude.config, etude.y, etude.plis
    oof = pd.DataFrame({"ligne": np.arange(len(y)), "pli": plis, "cible": y})
    resultats = []
    for essai in catalogue(cfg).values():
        if essai.famille != famille:
            continue
        X = etude.train[cfg["features_" + essai.variables]]
        scores = np.full(len(y), np.nan)
        seuil = 0.5 if hasattr(essai.estimateur, "predict_proba") else 0.0
        par_pli = []
        with threadpool_limits(limits=1):
            for pli in np.unique(plis):
                val = plis == pli
                pipeline = construire_pipeline(essai, cfg)
                pipeline.fit(X.loc[~val], y[~val])
                scores[val] = scores_positifs(pipeline, X.loc[val])
                par_pli.append({"pli": int(pli), "lignes": int(val.sum()),
                                **metriques(y[val], scores[val], seuil)})
        if not np.isfinite(scores).all():
            raise ValueError(f"Prédictions OOF incomplètes pour {essai.identifiant}.")
        oof[essai.identifiant] = scores
        aps = [m["ap"] for m in par_pli]
        resultats.append({
            "id": essai.identifiant, "nom": essai.nom, "famille": famille,
            "variables": essai.variables, "transformation": essai.transformation,
            "estimateur": type(essai.estimateur).__name__, "parametres": essai.estimateur.get_params(deep=False),
            "seuil_reference": seuil, "ap_moyenne": float(np.mean(aps)), "ap_ecart_type": float(np.std(aps)),
            "plis": par_pli, "oof": metriques(y, scores, seuil),
        })
    if not resultats:
        raise ValueError(f"Famille inconnue : {famille}")
    dossier = etude.dossier / "cv"
    contenu = oof.to_csv(index=False, float_format="%.17g").encode("utf-8")
    ecrire_fichier(dossier / f"{famille}_oof.csv", contenu)
    ecrire_json(dossier / f"{famille}.json", {
        "empreinte": etude.empreinte, "sha256_oof": hashlib.sha256(contenu).hexdigest(),
        "resultats": resultats,
    })
    return tableau_resultats(resultats)


def tableau_resultats(resultats):
    lignes = []
    for r in resultats:
        lignes.append({k: r[k] for k in ("id", "nom", "famille", "variables", "transformation",
                                         "ap_moyenne", "ap_ecart_type", "seuil_reference")}
                      | {"ap_oof": r["oof"]["ap"]}
                      | {k: r["oof"][k] for k in ("roc_auc", "rappel", "precision", "f1", "tp", "fn", "fp", "tn")})
    return pd.DataFrame(lignes).sort_values(["ap_moyenne", "ap_ecart_type", "id"],
                                            ascending=[False, True, True]).reset_index(drop=True)
