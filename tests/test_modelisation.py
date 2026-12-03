"""Vérifications des garanties de découpage, de seuil et de relecture du test final."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import joblib
import numpy as np
import pandas as pd

from ml2_projet.modeles import catalogue
from ml2_projet.modelisation import charger_etude, evaluer_famille
from ml2_projet.selection import exporter_gagnant, rassembler, seuil_f1


class ProtocoleTest(unittest.TestCase):
    def setUp(self):
        temporaire = tempfile.TemporaryDirectory()
        self.addCleanup(temporaire.cleanup)
        self.racine = Path(temporaire.name)
        self.processed = self.racine / "ressources" / "processed"
        self.processed.mkdir(parents=True)
        (self.racine / "uv.lock").write_text("environnement de test", encoding="utf-8")
        self.train = pd.DataFrame({
            "mesure": np.arange(12.0), "etoile": np.repeat(["a", "b", "c", "d"], 3),
            "cible": [1, 0, 0] * 4, "pli": [0] * 6 + [1] * 6,
        })
        self.train.to_parquet(self.processed / "train.parquet", index=False)
        test = pd.DataFrame({"mesure": [1., 5., 8.], "etoile": ["x", "y", "z"], "cible": [1, 0, 0]})
        test.to_parquet(self.processed / "test.parquet", index=False)
        self.cfg = {
            "graine": 17, "cible_binaire": "cible", "cible_classes": "classe_detaillee",
            "colonne_groupe": "etoile", "colonne_fold": "pli", "n_folds": 2,
            "features_app": ["mesure"], "features_etendu": ["mesure"],
            "features_categorielles_etendu": [], "features_indicateurs_etendu": [],
            "seuil_modalite_rare": 0.01, "tailles": {"train": 12, "test": 3},
            "positifs": {"train": 4, "test": 1},
        }
        (self.processed / "config_modelisation.json").write_text(json.dumps(self.cfg), encoding="utf-8")

    def test_refuse_une_etoile_dans_deux_plis(self):
        self.train.loc[0, "pli"] = 1
        self.train.to_parquet(self.processed / "train.parquet", index=False)
        with self.assertRaisesRegex(ValueError, "plusieurs plis"):
            charger_etude(self.racine)

    def test_egalite_f1_privilegie_le_rappel(self):
        y = np.array([1, 0, 0, 1])
        self.assertEqual(seuil_f1(y, np.array([0.9, 0.7, 0.5, 0.1])), 0.1)

    def test_export_applique_le_seuil_et_reutilise_le_test(self):
        etude = charger_etude(self.racine)
        reference = {"dummy": catalogue(self.cfg)["dummy"]}
        with (patch("ml2_projet.modelisation.catalogue", return_value=reference),
              patch("ml2_projet.selection.catalogue", return_value=reference)):
            evaluer_famille(etude, "lineaires")
            classement, oof, details = rassembler(etude)
            meta, dossier = exporter_gagnant(etude, classement, oof, details)
            self.assertLess(meta["seuil"], 0.5)
            pipeline = joblib.load(dossier / "pipeline.joblib")
            np.testing.assert_array_equal(pipeline.predict(self.train[["mesure"]]), np.ones(12))
            self.assertEqual((meta["test"]["tp"], meta["test"]["fp"]), (1, 2))
            with patch("ml2_projet.selection.pd.read_parquet", side_effect=AssertionError("test relu")):
                meme_meta, meme_dossier = exporter_gagnant(etude, classement, oof, details)
            self.assertEqual((meme_meta, meme_dossier), (meta, dossier))
