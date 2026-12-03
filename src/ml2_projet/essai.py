"""Description d'une variante comparée en validation croisée."""

from dataclasses import dataclass

from sklearn.base import BaseEstimator


@dataclass(frozen=True)
class Essai:
    identifiant: str
    nom: str
    famille: str
    variables: str
    transformation: str
    estimateur: BaseEstimator
