"""Comparaison des essais train, seuil OOF et publication de l'unique évaluation finale."""

import hashlib
import json
import platform
from importlib.metadata import version
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

import joblib
import numpy as np
import pandas as pd
from filelock import FileLock
from sklearn.metrics import precision_recall_curve
from threadpoolctl import threadpool_limits

from .modeles import catalogue, construire_pipeline
from .modelisation import (
    ecrire_fichier, ecrire_json, empreinte_fichier, evaluer_famille,
    metriques, scores_positifs, tableau_resultats,
)


def lire_resultats_famille(etude, famille, *, entrainer_si_absents=False):
    """Relit les prédictions OOF d'une seule famille, alignées sur les lignes du train."""
    dossier = etude.dossier / "cv"
    chemin = dossier / f"{famille}.json"
    chemin_oof = dossier / f"{famille}_oof.csv"
    attendus = {e.identifiant for e in catalogue(etude.config).values() if e.famille == famille}
    if not attendus:
        raise ValueError(f"Famille inconnue : {famille}")
    if not chemin.is_file() or not chemin_oof.is_file():
        if not entrainer_si_absents:
            raise FileNotFoundError(f"Résultats absents pour {famille}. Exécuter les notebooks 05 à 07.")
        evaluer_famille(etude, famille)
    bilan = json.loads(chemin.read_bytes())
    contenu = chemin_oof.read_bytes()
    if bilan["empreinte"] != etude.empreinte or hashlib.sha256(contenu).hexdigest() != bilan["sha256_oof"]:
        raise ValueError(f"Les fichiers de {famille} ne correspondent pas au même essai.")
    # La lecture en float Python préserve les seuils écrits à 17 chiffres dans le CSV.
    oof = pd.read_csv(BytesIO(contenu), converters=dict.fromkeys(attendus, float))
    recus = [r["id"] for r in bilan["resultats"]]
    if len(recus) != len(attendus) or set(recus) != attendus or set(oof) != attendus | {"ligne", "pli", "cible"}:
        raise ValueError(f"Catalogue incomplet ou inattendu pour {famille}.")
    if not (np.array_equal(oof["ligne"], np.arange(len(etude.y)))
            and np.array_equal(oof["pli"], etude.plis) and np.array_equal(oof["cible"], etude.y)
            and np.isfinite(oof[recus]).all().all()):
        raise ValueError(f"Prédictions de {famille} incompatibles avec les lignes du train.")
    return {r["id"]: r for r in bilan["resultats"]}, oof[recus]


def rassembler(etude):
    details, tableaux_oof = {}, []
    for famille in dict.fromkeys(e.famille for e in catalogue(etude.config).values()):
        resultats, scores = lire_resultats_famille(etude, famille)
        details.update(resultats)
        tableaux_oof.append(scores)
    classement = tableau_resultats(details.values())
    ecrire_fichier(etude.dossier / "classement.csv", classement.to_csv(index=False).encode("utf-8"))
    return classement, pd.concat(tableaux_oof, axis=1), details


def seuil_f1(y, scores):
    """Maximum de F1, puis du rappel, puis du seuil en cas d'égalité."""
    precision, rappel, seuils = precision_recall_curve(y, scores)
    precision, rappel = precision[:-1], rappel[:-1]
    denominateur = precision + rappel
    f1 = np.divide(2 * precision * rappel, denominateur, out=np.zeros_like(rappel), where=denominateur > 0)
    ordre = np.lexsort((seuils, rappel, f1))
    return float(seuils[ordre[-1]])


def choisir(etude, classement, oof):
    """Retient le premier du classement par AP moyenne et règle son seuil par F1 hors pli."""
    identifiant = classement.iloc[0]["id"]
    return identifiant, seuil_f1(etude.y, oof[identifiant].to_numpy())


def exporter_gagnant(etude, classement, oof, details):
    identifiant, seuil = choisir(etude, classement, oof)
    cfg = etude.config
    essai = catalogue(cfg)[identifiant]
    colonnes = cfg["features_" + essai.variables]
    scores_oof = oof[identifiant].to_numpy()
    # Le test entre ici, une fois tous les choix figés. Son empreinte identifie la livraison.
    chemin_test = etude.racine / "ressources" / "processed" / "test.parquet"
    hash_test = empreinte_fichier(chemin_test)
    cle = hashlib.sha256(hash_test.encode() + identifiant.encode() + scores_oof.tobytes()
                         + seuil.hex().encode()).hexdigest()[:16]
    parent = etude.dossier / "final"
    parent.mkdir(parents=True, exist_ok=True)
    destination = parent / cle
    with FileLock(str(parent / f"{cle}.lock")):
        if destination.exists():
            meta = json.loads((destination / "metadonnees.json").read_bytes())
            if empreinte_fichier(destination / "pipeline.joblib") != meta["sha256_pipeline"]:
                raise ValueError("Le pipeline exporté ne correspond plus aux métadonnées.")
            return meta, destination

        X = etude.train[colonnes]
        pipeline = construire_pipeline(essai, cfg, seuil=seuil)
        with threadpool_limits(limits=1):
            pipeline.fit(X, etude.y)
        with TemporaryDirectory(dir=parent) as temporaire:
            livraison = Path(temporaire) / "livraison"
            livraison.mkdir()
            chemin_modele = livraison / "pipeline.joblib"
            joblib.dump(pipeline, chemin_modele, compress=3)
            relu = joblib.load(chemin_modele)
            exemple = X.head(32)
            np.testing.assert_array_equal(relu.predict(exemple), scores_positifs(pipeline, exemple) >= seuil)

            cible, groupe = cfg["cible_binaire"], cfg["colonne_groupe"]
            test = pd.read_parquet(chemin_test, columns=[*colonnes, cible, groupe])
            if test[[groupe, cible]].isna().any().any() or set(test[cible]) != {0, 1}:
                raise ValueError("Le test doit contenir deux classes et des étoiles renseignées.")
            if set(test[groupe]).intersection(etude.train[groupe]):
                raise ValueError("Une étoile du test apparaît dans le train.")
            if len(test) != cfg["tailles"]["test"] or int(test[cible].sum()) != cfg["positifs"]["test"]:
                raise ValueError("Le test et la configuration du notebook 04 sont incompatibles.")
            # Un seul passage du modèle sur le test. La matrice et les métriques utilisent ces scores.
            with threadpool_limits(limits=1):
                scores_test = scores_positifs(relu, test[colonnes])
            bilan_test = metriques(test[cible], scores_test, seuil)
            cv = details[identifiant]
            meta = {
                "id": identifiant, "nom": essai.nom, "estimateur": cv["estimateur"],
                "hyperparametres": cv["parametres"], "jeu_variables": essai.variables,
                "transformation": essai.transformation, "colonnes_attendues": colonnes,
                "types_entree": {c: str(X[c].dtype) for c in colonnes}, "cible": cible,
                "classe_positive": 1, "graine": cfg["graine"], "groupe": groupe, "n_plis": cfg["n_folds"],
                "selection": "AP moyenne par pli décroissante, écart-type croissant, identifiant croissant",
                "score": "predict_proba" if hasattr(essai.estimateur, "predict_proba") else "decision_function",
                "seuil": seuil, "critere_seuil": "F1 OOF maximal, puis rappel maximal, puis seuil maximal",
                "decision": "score >= seuil", "ap_cv_moyenne": cv["ap_moyenne"],
                "ap_cv_ecart_type": cv["ap_ecart_type"], "metriques_par_pli_seuil_reference": cv["plis"],
                "seuil_reference": cv["seuil_reference"], "oof_au_seuil_choisi": metriques(etude.y, scores_oof, seuil),
                "test": bilan_test, "tailles": cfg["tailles"], "positifs": cfg["positifs"],
                "empreinte_experience": etude.empreinte, "sha256_test": hash_test,
                "sha256_pipeline": empreinte_fichier(chemin_modele), "python": platform.python_version(),
                "versions": {n: version(n) for n in ("scikit-learn", "numpy", "pandas", "torch", "joblib")},
            }
            ecrire_json(livraison / "metadonnees.json", meta)
            livraison.rename(destination)
        return meta, destination
