"""Vérifie les deux lectures d'une prédiction hors pli dans les figures."""

import unittest

import matplotlib
import numpy as np

matplotlib.use("Agg")
from matplotlib import pyplot as plt

from ml2_projet.diagnostics import figure_modele
from ml2_projet.modelisation import metriques


class DiagnosticsTest(unittest.TestCase):
    def setUp(self):
        self.y = np.array([0, 0, 0, 1, 1])
        self.addCleanup(plt.close, "all")

    def test_marge_nulle_incluse_et_normalisation_par_classe_reelle(self):
        scores = np.array([-1.0, -0.5, 0.3, 0.0, -0.1])
        mesures = metriques(self.y, scores, seuil=0.0)
        resultat = {"nom": "SVM", "seuil_reference": 0.0, "oof": mesures}
        matrice, courbe = figure_modele(self.y, scores, resultat).axes
        np.testing.assert_allclose(matrice.images[0].get_array(), [[2 / 3, 1 / 3], [0.5, 0.5]])
        self.assertEqual([t.get_text() for t in matrice.texts][::2], ["2", "1", "1", "1"])
        np.testing.assert_allclose(courbe.collections[0].get_offsets(), [[0.5, 0.5]])

    def test_reference_sans_alerte_sans_point_de_precision(self):
        scores = np.full(len(self.y), 0.1)
        resultat = {"nom": "Référence", "seuil_reference": 0.5, "oof": metriques(self.y, scores, 0.5)}
        matrice, courbe = figure_modele(self.y, scores, resultat).axes
        np.testing.assert_array_equal(matrice.images[0].get_array(), [[1, 0], [1, 0]])
        self.assertEqual(len(courbe.collections), 0)
