# ML2_Projet

## Contributeurs : 
- Alexandre Avedissian
- Candice Giami
- Carlos Okinda
- Joe Haifa
- Nathan Thibaudeau

## Comment contribuer
En étant à la racine du projet, il faut réaliser plusieurs étapes :
1. Utiliser la dernière version du repo : `git pull`
2. Installer l'environnement : ```uv sync```
3. Utiliser l'environnement : `.venv\Scripts\activate`
4. Créer la branche : `git checkout -b <branch>`

## Règles d'appellation des branches
Le format sera type/partie/détail
### Type
- feat : ajout d'une feature
- fix : debugging
- chore : tâche hors code 
- test : testing de fonctions
### Partie
Concerne la partie du projet concernée : analyse univariée, interface, docker...
### Détail
Description rapide du travail, par exemple : liaison-interface-api

## Comparer les modèles EVE

Depuis la racine du dépôt, placer le catalogue dans `ressources/raw/data.csv`. Les notebooks 03 et 04 produisent les Parquet et la configuration de modélisation. Avec ces fichiers déjà présents, exécuter directement la dernière commande.

```powershell
uv sync --locked
uv run --locked jupyter nbconvert --to notebook --execute --inplace --ExecutePreprocessor.timeout=1200 notebooks/preprocessing/03_nettoyage_donnees.ipynb notebooks/preprocessing/04_preparation_modelisation.ipynb
uv run --locked jupyter nbconvert --to notebook --execute --inplace --ExecutePreprocessor.timeout=1200 "notebooks/modelisation/0*.ipynb"
```

Les notebooks 05, 06 et 07 comparent les modèles linéaires, les arbres et les réseaux tabulaires sur les plis par étoile du notebook 04. Le [notebook 08](notebooks/modelisation/08_comparaison_selection_export.ipynb) classe les essais par Average Precision moyenne, choisit le seuil sur les prédictions hors pli et évalue le gagnant sur le test.

Dans chaque notebook de famille, les sections 2 à 5 présentent les métriques, une matrice de confusion et une courbe précision–rappel par variante, puis l’AP par pli et une interprétation des écarts. Les figures sont aussi enregistrées dans `figures/<famille>/` sous le dossier de l’expérience. Réexécuter un notebook de famille relit ses prédictions hors pli vérifiées ou les calcule si elles sont absentes.

Les résultats de chaque expérience sont disponibles dans `artifacts/modelisation/<empreinte>/`. Le dossier `cv/` contient les scores individuels et les métriques par pli. `classement.csv` réunit les variantes. Le notebook 08 indique le dossier final contenant `pipeline.joblib` et `metadonnees.json`. La méthode `predict` du pipeline applique directement le seuil retenu aux colonnes décrites dans le JSON.

Les contrôles du découpage, du choix du seuil et de la réutilisation de l’évaluation finale s’exécutent avec `uv run --locked python -m unittest discover -s tests -v`.
