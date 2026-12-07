"""Données et provenance d'une expérience de modélisation."""

from dataclasses import dataclass
from pathlib import Path

import pandas as pd


@dataclass
class Etude:
    racine: Path
    config: dict
    train: pd.DataFrame
    empreinte: str

    @property
    def dossier(self):
        return self.racine / "artifacts" / "modelisation" / self.empreinte[:16]

    @property
    def y(self):
        return self.train[self.config["cible_binaire"]].to_numpy(dtype=int)

    @property
    def plis(self):
        return self.train[self.config["colonne_fold"]].to_numpy()
