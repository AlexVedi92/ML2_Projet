# Colonnes exclues du jeu nettoyé EVE

Le notebook 03 a écarté **93 colonnes** de la table utilisée pour le projet. Elles restent disponibles dans le CSV brut, notamment pour vérifier les mesures et leurs incertitudes.

Le [dictionnaire](dictionnaire_colonnes.md) donne la définition des champs, les unités et les noms après nettoyage.

## Biais d'observation (3)

| Colonne brute | Valeurs manquantes | Motif |
|---|---:|---|
| `P_DISCOVERY_FACILITY` | 0.00 % | 70 modalités liées à l'historique des télescopes (Kepler/K2/TESS) : biais instrumental (NB01). |
| `P_YEAR` | 0.00 % | Année de découverte : biais historique des relevés, sans lien physique (NB01). |
| `S_DISTANCE` | 0.38 % | Distance à la Terre : effet de sélection (les vitesses radiales ciblent des naines M proches) ; sans rapport avec l'habitabilité intrinsèque d'une planète saisie dans l'application. |

## Erreurs de mesure (32)

| Colonne brute | Valeurs manquantes | Motif |
|---|---:|---|
| `P_MASS_ERROR_MIN` | 55.24 % | Incertitude asymétrique réservée à l'audit et à la propagation des erreurs. |
| `P_MASS_ERROR_MAX` | 55.24 % | Incertitude asymétrique réservée à l'audit et à la propagation des erreurs. |
| `P_RADIUS_ERROR_MIN` | 31.29 % | Incertitude asymétrique réservée à l'audit et à la propagation des erreurs. |
| `P_RADIUS_ERROR_MAX` | 31.29 % | Incertitude asymétrique réservée à l'audit et à la propagation des erreurs. |
| `P_PERIOD_ERROR_MIN` | 13.00 % | Incertitude asymétrique réservée à l'audit et à la propagation des erreurs. |
| `P_PERIOD_ERROR_MAX` | 13.00 % | Incertitude asymétrique réservée à l'audit et à la propagation des erreurs. |
| `P_SEMI_MAJOR_AXIS_ERROR_MIN` | 51.83 % | Incertitude asymétrique réservée à l'audit et à la propagation des erreurs. |
| `P_SEMI_MAJOR_AXIS_ERROR_MAX` | 51.83 % | Incertitude asymétrique réservée à l'audit et à la propagation des erreurs. |
| `P_ECCENTRICITY_ERROR_MIN` | 71.16 % | Incertitude asymétrique réservée à l'audit et à la propagation des erreurs. |
| `P_ECCENTRICITY_ERROR_MAX` | 71.16 % | Incertitude asymétrique réservée à l'audit et à la propagation des erreurs. |
| `P_INCLINATION_ERROR_MIN` | 69.28 % | Incertitude asymétrique réservée à l'audit et à la propagation des erreurs. |
| `P_INCLINATION_ERROR_MAX` | 69.32 % | Incertitude asymétrique réservée à l'audit et à la propagation des erreurs. |
| `P_OMEGA_ERROR_MIN` | 72.76 % | Incertitude asymétrique réservée à l'audit et à la propagation des erreurs. |
| `P_OMEGA_ERROR_MAX` | 72.76 % | Incertitude asymétrique réservée à l'audit et à la propagation des erreurs. |
| `S_MAG_ERROR_MIN` | 4.16 % | Incertitude asymétrique réservée à l'audit et à la propagation des erreurs. |
| `S_MAG_ERROR_MAX` | 4.05 % | Incertitude asymétrique réservée à l'audit et à la propagation des erreurs. |
| `S_DISTANCE_ERROR_MIN` | 2.27 % | Incertitude asymétrique réservée à l'audit et à la propagation des erreurs. |
| `S_DISTANCE_ERROR_MAX` | 2.27 % | Incertitude asymétrique réservée à l'audit et à la propagation des erreurs. |
| `S_TEMPERATURE_ERROR_MIN` | 7.73 % | Incertitude asymétrique réservée à l'audit et à la propagation des erreurs. |
| `S_TEMPERATURE_ERROR_MAX` | 7.30 % | Incertitude asymétrique réservée à l'audit et à la propagation des erreurs. |
| `S_MASS_ERROR_MIN` | 5.20 % | Incertitude asymétrique réservée à l'audit et à la propagation des erreurs. |
| `S_MASS_ERROR_MAX` | 4.82 % | Incertitude asymétrique réservée à l'audit et à la propagation des erreurs. |
| `S_RADIUS_ERROR_MIN` | 7.38 % | Incertitude asymétrique réservée à l'audit et à la propagation des erreurs. |
| `S_RADIUS_ERROR_MAX` | 7.05 % | Incertitude asymétrique réservée à l'audit et à la propagation des erreurs. |
| `S_METALLICITY_ERROR_MIN` | 13.18 % | Incertitude asymétrique réservée à l'audit et à la propagation des erreurs. |
| `S_METALLICITY_ERROR_MAX` | 13.18 % | Incertitude asymétrique réservée à l'audit et à la propagation des erreurs. |
| `S_AGE_ERROR_MIN` | 26.04 % | Incertitude asymétrique réservée à l'audit et à la propagation des erreurs. |
| `S_AGE_ERROR_MAX` | 26.04 % | Incertitude asymétrique réservée à l'audit et à la propagation des erreurs. |
| `S_LOG_LUM_ERROR_MIN` | 42.85 % | Incertitude asymétrique réservée à l'audit et à la propagation des erreurs. |
| `S_LOG_LUM_ERROR_MAX` | 42.54 % | Incertitude asymétrique réservée à l'audit et à la propagation des erreurs. |
| `S_LOG_G_ERROR_MIN` | 7.52 % | Incertitude asymétrique réservée à l'audit et à la propagation des erreurs. |
| `S_LOG_G_ERROR_MAX` | 7.52 % | Incertitude asymétrique réservée à l'audit et à la propagation des erreurs. |

## Hors du périmètre du modèle (4)

| Colonne brute | Valeurs manquantes | Motif |
|---|---:|---|
| `P_INCLINATION` | 23.41 % | 23,4 % de NaN, non saisissable dans l'application et sans lien avec les critères d'habitabilité du HWC. |
| `P_OMEGA` | 70.37 % | Argument du périastre : 70,4 % de NaN, sans lien avec l'habitabilité. |
| `S_TYPE` | 63.90 % | Type spectral brut : 63,9 % de NaN, redondant avec S_TYPE_TEMP (complet à 96,5 %). |
| `S_MAG` | 3.91 % | Éclat apparent lié à la détectabilité depuis la Terre. |

## Identifiants & métadonnées (12)

| Colonne brute | Valeurs manquantes | Motif |
|---|---:|---|
| `P_UPDATE` | 0.00 % | Date de mise à jour de la ligne : métadonnée sans lien physique avec l'habitabilité. |
| `S_NAME_HD` | 82.66 % | Identifiant secondaire (catalogue HD), 82,7 % de NaN. |
| `S_NAME_HIP` | 81.78 % | Identifiant secondaire (catalogue Hipparcos), 81,8 % de NaN. |
| `S_RA` | 0.00 % | Ascension droite : position dans le ciel, risque d'apprendre la géométrie des relevés (ex. champ de Kepler). |
| `S_DEC` | 0.00 % | Déclinaison : position dans le ciel, risque d'apprendre la géométrie des relevés (ex. champ de Kepler). |
| `S_RA_STR` | 0.00 % | Coordonnée céleste en texte : identifiant de position, pas une propriété physique. |
| `S_DEC_STR` | 0.00 % | Coordonnée céleste en texte : identifiant de position, pas une propriété physique. |
| `S_RA_TXT` | 0.00 % | Coordonnée céleste en texte : identifiant de position, pas une propriété physique. |
| `S_DEC_TXT` | 0.00 % | Coordonnée céleste en texte : identifiant de position, pas une propriété physique. |
| `S_CONSTELLATION` | 0.00 % | Constellation : métadonnée de position. |
| `S_CONSTELLATION_ABR` | 0.00 % | Constellation (abréviation) : métadonnée de position. |
| `S_CONSTELLATION_ENG` | 0.00 % | Constellation (nom anglais) : métadonnée de position. |

## Indicateurs _LIMIT non retenus (11)

| Colonne brute | Valeurs manquantes | Motif |
|---|---:|---|
| `P_RADIUS_LIMIT` | 0.00 % | Constant à 0 ou < 100 cas non nuls, ou variable associée non conservée (section 4). |
| `P_PERIOD_LIMIT` | 0.00 % | Constant à 0 ou < 100 cas non nuls, ou variable associée non conservée (section 4). |
| `P_SEMI_MAJOR_AXIS_LIMIT` | 0.00 % | Constant à 0 ou < 100 cas non nuls, ou variable associée non conservée (section 4). |
| `P_INCLINATION_LIMIT` | 0.00 % | Constant à 0 ou < 100 cas non nuls, ou variable associée non conservée (section 4). |
| `P_OMEGA_LIMIT` | 0.00 % | Constant à 0 ou < 100 cas non nuls, ou variable associée non conservée (section 4). |
| `S_TEMPERATURE_LIMIT` | 0.00 % | Constant à 0 ou < 100 cas non nuls, ou variable associée non conservée (section 4). |
| `S_MASS_LIMIT` | 0.00 % | Constant à 0 ou < 100 cas non nuls, ou variable associée non conservée (section 4). |
| `S_RADIUS_LIMIT` | 0.00 % | Constant à 0 ou < 100 cas non nuls, ou variable associée non conservée (section 4). |
| `S_METALLICITY_LIMIT` | 0.00 % | Constant à 0 ou < 100 cas non nuls, ou variable associée non conservée (section 4). |
| `S_LOG_LUM_LIMIT` | 0.00 % | Constant à 0 ou < 100 cas non nuls, ou variable associée non conservée (section 4). |
| `S_LOG_G_LIMIT` | 0.00 % | Constant à 0 ou < 100 cas non nuls, ou variable associée non conservée (section 4). |

## Leakage (lié à la cible) (17)

| Colonne brute | Valeurs manquantes | Motif |
|---|---:|---|
| `P_TEMP_SURF` | 56.40 % | Température de surface modélisée avec effet de serre : modélisée sous hypothèse d’atmosphère terrestre et réservée à l’audit. |
| `P_TEMP_SURF_MIN` | 4.18 % | Minimum orbital de la température de surface modélisée (même logique que P_TEMP_SURF). |
| `P_TEMP_SURF_MAX` | 4.18 % | Maximum orbital de la température de surface modélisée (même logique que P_TEMP_SURF). |
| `P_TYPE` | 0.13 % | Classe masse/rayon (Terran, Superterran...) calculée par le catalogue ; reproduit la séparation classe 1 / classe 2 (NB02). |
| `S_HZ_OPT_MIN` | 4.16 % | Borne de la zone habitable de l'étoile : sert directement à calculer P_HABZONE_* et donc P_HABITABLE. |
| `S_HZ_OPT_MAX` | 4.16 % | Borne de la zone habitable de l'étoile : sert directement à calculer P_HABZONE_* et donc P_HABITABLE. |
| `S_HZ_CON_MIN` | 4.16 % | Borne de la zone habitable de l'étoile : sert directement à calculer P_HABZONE_* et donc P_HABITABLE. |
| `S_HZ_CON_MAX` | 4.16 % | Borne de la zone habitable de l'étoile : sert directement à calculer P_HABZONE_* et donc P_HABITABLE. |
| `S_HZ_CON0_MIN` | 4.16 % | Borne de la zone habitable de l'étoile : sert directement à calculer P_HABZONE_* et donc P_HABITABLE. |
| `S_HZ_CON0_MAX` | 4.16 % | Borne de la zone habitable de l'étoile : sert directement à calculer P_HABZONE_* et donc P_HABITABLE. |
| `S_HZ_CON1_MIN` | 4.16 % | Borne de la zone habitable de l'étoile : sert directement à calculer P_HABZONE_* et donc P_HABITABLE. |
| `S_HZ_CON1_MAX` | 4.16 % | Borne de la zone habitable de l'étoile : sert directement à calculer P_HABZONE_* et donc P_HABITABLE. |
| `S_ABIO_ZONE` | 3.98 % | Bord externe de la zone d'abiogenèse : zone stellaire dérivée, proche de la définition de la zone habitable. |
| `P_HABZONE_OPT` | 0.00 % | Appartenance à la zone habitable optimiste : condition nécessaire de P_HABITABLE (70/70 habitables, NB02). |
| `P_HABZONE_CON` | 0.00 % | Appartenance à la zone habitable prudente : variable dérivée du même calcul que la cible. |
| `P_TYPE_TEMP` | 4.18 % | Classification thermique Hot/Warm/Cold : toutes les habitables sont 'Warm' (70/70, NB02). |
| `P_ESI` | 4.30 % | Indice de ressemblance à la Terre. Il combine des informations de taille et de flux déjà présentes dans les entrées étudiées au notebook 02. |

## Redondance (14)

| Colonne brute | Valeurs manquantes | Motif |
|---|---:|---|
| `S_LOG_LUM` | 4.20 % | Log10 de S_LUMINOSITY (Spearman = 1,0000, NB02). |
| `S_LOG_G` | 4.39 % | Redondante avec la masse et le rayon de l'étoile (\|rho\| = 0,95 avec S_RADIUS, NB02). |
| `P_POTENTIAL` | 0.13 % | Potentiel gravitationnel de surface, proportionnel au carré de la vitesse de libération à conventions cohérentes. |
| `P_HILL_SPHERE` | 0.21 % | Rayon de la sphère de Hill : calculable à partir de P_MASS, S_MASS et P_SEMI_MAJOR_AXIS. |
| `P_DISTANCE` | 0.07 % | Distance orbitale moyenne dérivée du demi-grand axe et de l'excentricité. |
| `P_PERIASTRON` | 0.07 % | Distance au périastre dérivée de l'orbite. |
| `P_APASTRON` | 0.07 % | Distance à l'apoastre dérivée de l'orbite. |
| `P_DISTANCE_EFF` | 0.07 % | Distance thermique effective dérivée de l'orbite. |
| `P_FLUX_MIN` | 4.18 % | Variante de P_FLUX au point extrême de l'orbite excentrique ; on garde P_FLUX. |
| `P_FLUX_MAX` | 4.18 % | Variante de P_FLUX au point extrême de l'orbite excentrique ; on garde P_FLUX. |
| `P_TEMP_EQUIL_MIN` | 4.18 % | Variante de P_TEMP_EQUIL liée à l'excentricité ; on garde P_TEMP_EQUIL. |
| `P_TEMP_EQUIL_MAX` | 4.18 % | Variante de P_TEMP_EQUIL liée à l'excentricité ; on garde P_TEMP_EQUIL. |
| `S_SNOW_LINE` | 4.16 % | Ligne des glaces modélisée, fortement corrélée à la luminosité dans cet instantané. |
| `S_TIDAL_LOCK` | 0.07 % | Bord de la zone de verrouillage gravitationnel modélisée, dépendant d'hypothèses de marées. |
