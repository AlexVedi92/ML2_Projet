# Fichiers d'exemple — import de fichier

`exemple_import_predictions.csv` (et sa variante `.xlsx`) permet de tester l'onglet **Import de fichier (CSV / XLSX / Parquet)** de l'interface web, qui envoie le fichier à `POST /predict/file`.

- **Contenu** : 30 exoplanètes réelles tirées de `ressources/raw/data.csv` après nettoyage (`src/training/cleaning.py`), **sans la cible** (`habitabilite_classe` / `est_habitable`). Le catalogue HWC en classe 10 d'entre elles comme candidates habitables (TRAPPIST-1 e, Kepler-186 f, Proxima Cen b…) ; les 20 autres sont des Jupiters chauds, des super-Terres trop irradiées, etc.
- **Format** : séparateur `,`, décimales avec `.`, en-têtes avec les noms de colonnes EVE (`planete_rayon_terre`, `etoile_temperature_k`, …). Les 4 variables obligatoires sont toujours renseignées. Les 12 variables optionnelles du modèle `etendu` sont présentes, et 3 lignes ont volontairement des cases optionnelles vides (Proxima Cen b, K2-18 b, HR 8799 b). Les colonnes descriptives en plus (densité, période, méthode de détection…) sont ignorées par l'API, mais elles sont affichées dans l'aperçu.
- **Utilisation** : ouvrir http://localhost:8000, onglet **Import de fichier**, puis glisser-déposer le fichier.
- **Résultat attendu** (champion `rf`, seuil 0,36) : 30 lignes validées, 0 erreur, ~11 planètes « Potentiellement habitable » (les 10 candidates HWC + TRAPPIST-1 h, juste au-dessus du seuil). Ces planètes font partie du jeu d'entraînement, donc les probabilités sont très tranchées. Le fichier sert à tester l'import, pas à évaluer le modèle.

Les fichiers de ce dossier sont versionnés grâce à une exception dans `.gitignore`.
