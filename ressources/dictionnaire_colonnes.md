# Dictionnaire des colonnes du projet EVE

Ce document couvre les champs du CSV local, les champs créés pendant le nettoyage et le pli créé pendant la préparation à la modélisation. Les pourcentages de valeurs manquantes sont recalculés à chaque exécution du notebook 03.

- ⊕ désigne la Terre, ☉ le Soleil et UA l'unité astronomique.
- La colonne « origine » décrit le type d'information. La référence de mesure d'une planète particulière se vérifie dans les publications ou dans la NASA Exoplanet Archive.
- Les titres montrent le nom brut, puis le nom après nettoyage quand la colonne est conservée. « Exclue » indique qu’elle n’a aucun nom dans le jeu nettoyé. Les champs créés portent leur nom final.
- Un tiret marque une information sans objet. Un indicateur de limite égal à 0 signifie qu’aucune borne n’est signalée.
- Le classement PHL se fonde sur des critères de taille et d'orbite. Les incertitudes et drapeaux du CSV sont utiles pour examiner la stabilité du classement.

Sources [méthode HWC](https://phl.upr.edu/hwc) · [données HWC](https://phl.upr.edu/hwc/data) · [glossaire historique PHL](https://phl.upr.edu/projects/habitable-exoplanets-catalog/hec-data-of-potentially-habitable-worlds/phls-exoplanets-catalog) · [définitions NASA](https://exoplanetarchive.ipac.caltech.edu/docs/API_TD_columns.html).

## Correspondance rapide des noms

| Nom d’origine dans le HWC | Nom dans les sorties EVE |
|---|---|
| `P_NAME` | `planete_nom` |
| `P_DETECTION` | `methode_detection` |
| `P_MASS` | `planete_masse_terre` |
| `P_MASS_LIMIT` | `masse_est_une_borne` |
| `P_MASS_ORIGIN` | `masse_origine` |
| `P_RADIUS` | `planete_rayon_terre` |
| `P_PERIOD` | `planete_periode_jours` |
| `P_SEMI_MAJOR_AXIS` | `planete_demi_grand_axe_ua` |
| `P_ECCENTRICITY` | `planete_excentricite` |
| `P_ECCENTRICITY_LIMIT` | `excentricite_est_une_borne` |
| `S_NAME` | `etoile_nom` |
| `S_TEMPERATURE` | `etoile_temperature_k` |
| `S_MASS` | `etoile_masse_soleil` |
| `S_RADIUS` | `etoile_rayon_soleil` |
| `S_METALLICITY` | `etoile_metallicite_dex` |
| `S_AGE` | `etoile_age_gyr` |
| `S_AGE_LIMIT` | `age_est_une_borne` |
| `P_ESCAPE` | `planete_vitesse_liberation_terre` |
| `P_GRAVITY` | `planete_gravite_terre` |
| `P_DENSITY` | `planete_densite_terre` |
| `P_FLUX` | `planete_flux_recu_terre` |
| `P_TEMP_EQUIL` | `planete_temp_equilibre_k` |
| `S_TYPE_TEMP` | `etoile_type_spectral` |
| `S_LUMINOSITY` | `etoile_luminosite_soleil` |
| `P_HABITABLE` | `habitabilite_classe` |
| Créée par EVE | `est_habitable` |
| Créée par EVE | `habitabilite_libelle` |
| Créée par EVE | `densite_elevee` |
| Créée par EVE | `fold` |

## Définitions détaillées

### `P_NAME` → `planete_nom`

**Nom d’origine** `P_NAME` · **Nom après nettoyage** `planete_nom`

Identifiant de l'exoplanète dans cet instantané. Clé de jointure et de contrôle des doublons.

**Unité** — · **Origine** Métadonnée · **Rôle** identifiant

Conservée avec typage explicite et nettoyage des textes.

**Valeurs manquantes** brut 0.00 % · nettoyé 0.00 %

### `P_DETECTION` → `methode_detection`

**Nom d’origine** `P_DETECTION` · **Nom après nettoyage** `methode_detection`

Méthode de découverte. Transit = baisse de luminosité, vitesse radiale = déplacement Doppler. Utile pour auditer les biais.

**Unité** — · **Origine** Métadonnée · **Rôle** catégorielle (biais)

Conservée avec typage explicite et nettoyage des textes.

**Valeurs manquantes** brut 0.00 % · nettoyé 0.00 %

### `P_DISCOVERY_FACILITY` → Exclue

**Nom d’origine** `P_DISCOVERY_FACILITY` · **Nom après nettoyage** Exclue

Mission, observatoire ou installation créditée pour la découverte.

**Unité** — · **Origine** Métadonnée · **Rôle** Biais d'observation

70 modalités liées à l'historique des télescopes (Kepler/K2/TESS) : biais instrumental (NB01).

**Valeurs manquantes** brut 0.00 % · nettoyé —

### `P_YEAR` → Exclue

**Nom d’origine** `P_YEAR` · **Nom après nettoyage** Exclue

Année de découverte. Dépend de l'histoire des relevés.

**Unité** année · **Origine** Métadonnée · **Rôle** Biais d'observation

Année de découverte : biais historique des relevés, sans lien physique (NB01).

**Valeurs manquantes** brut 0.00 % · nettoyé —

### `P_UPDATE` → Exclue

**Nom d’origine** `P_UPDATE` · **Nom après nettoyage** Exclue

Date de mise à jour associée à la ligne. Elle ne donne pas la date de téléchargement du CSV.

**Unité** date ISO · **Origine** Métadonnée · **Rôle** Identifiants & métadonnées

Date de mise à jour de la ligne : métadonnée sans lien physique avec l'habitabilité.

**Valeurs manquantes** brut 0.00 % · nettoyé —

### `P_MASS` → `planete_masse_terre`

**Nom d’origine** `P_MASS` · **Nom après nettoyage** `planete_masse_terre`

Masse planétaire, minimale ou estimée selon P_MASS_ORIGIN. Vérifier aussi P_MASS_LIMIT. 1 M⊕ correspond à la masse de la Terre.

**Unité** M⊕ · **Origine** Observation ou estimation · **Rôle** variable

Valeurs nulles ou négatives mises à manquant.

**Valeurs manquantes** brut 0.13 % · nettoyé 0.00 %

### `P_MASS_ERROR_MIN` → Exclue

**Nom d’origine** `P_MASS_ERROR_MIN` · **Nom après nettoyage** Exclue

Incertitude inférieure, généralement signée négativement, autour de P_MASS, dans la même unité. Vérifier l'intervalle de confiance dans la publication.

**Unité** M⊕ · **Origine** Incertitude de la source · **Rôle** Erreurs de mesure

Incertitude asymétrique réservée à l'audit et à la propagation des erreurs.

**Valeurs manquantes** brut 55.24 % · nettoyé —

### `P_MASS_ERROR_MAX` → Exclue

**Nom d’origine** `P_MASS_ERROR_MAX` · **Nom après nettoyage** Exclue

Incertitude supérieure, généralement positive, autour de P_MASS, dans la même unité. Vérifier l'intervalle de confiance dans la publication.

**Unité** M⊕ · **Origine** Incertitude de la source · **Rôle** Erreurs de mesure

Incertitude asymétrique réservée à l'audit et à la propagation des erreurs.

**Valeurs manquantes** brut 55.24 % · nettoyé —

### `P_MASS_LIMIT` → `masse_est_une_borne`

**Nom d’origine** `P_MASS_LIMIT` · **Nom après nettoyage** `masse_est_une_borne`

Indique une éventuelle limite sur P_MASS. ±1 signale une borne, 0 une absence de drapeau. Vérifier le sens dans la référence du champ.

**Unité** code signé · **Origine** Drapeau de la source · **Rôle** indicateur

Valeur absolue du drapeau source. 1 = borne signalée, 0 = aucune borne signalée, NA = drapeau indisponible.

**Valeurs manquantes** brut 0.00 % · nettoyé 0.00 %

### `P_MASS_ORIGIN` → `masse_origine`

**Nom d’origine** `P_MASS_ORIGIN` · **Nom après nettoyage** `masse_origine`

Mass = masse cataloguée, Msini = M sin(i), Msin(i)/sin(i) = corrigée avec l'inclinaison disponible, M-R relationship = estimation par relation masse–rayon.

**Unité** — · **Origine** Provenance · **Rôle** catégorielle

Libellés normalisés en français. La valeur minimale reste distincte d'une estimation masse–rayon.

**Valeurs manquantes** brut 0.00 % · nettoyé 0.00 %

### `P_RADIUS` → `planete_rayon_terre`

**Nom d’origine** `P_RADIUS` · **Nom après nettoyage** `planete_rayon_terre`

Rayon planétaire. Peut être inféré du transit et du rayon stellaire, ou estimé à partir de la masse. Un rayon sans barre d'erreur ne prouve pas une estimation.

**Unité** R⊕ · **Origine** Observation ou estimation · **Rôle** variable

Valeurs nulles ou négatives mises à manquant.

**Valeurs manquantes** brut 0.13 % · nettoyé 0.00 %

### `P_RADIUS_ERROR_MIN` → Exclue

**Nom d’origine** `P_RADIUS_ERROR_MIN` · **Nom après nettoyage** Exclue

Incertitude inférieure, généralement signée négativement, autour de P_RADIUS, dans la même unité. Vérifier l'intervalle de confiance dans la publication.

**Unité** R⊕ · **Origine** Incertitude de la source · **Rôle** Erreurs de mesure

Incertitude asymétrique réservée à l'audit et à la propagation des erreurs.

**Valeurs manquantes** brut 31.29 % · nettoyé —

### `P_RADIUS_ERROR_MAX` → Exclue

**Nom d’origine** `P_RADIUS_ERROR_MAX` · **Nom après nettoyage** Exclue

Incertitude supérieure, généralement positive, autour de P_RADIUS, dans la même unité. Vérifier l'intervalle de confiance dans la publication.

**Unité** R⊕ · **Origine** Incertitude de la source · **Rôle** Erreurs de mesure

Incertitude asymétrique réservée à l'audit et à la propagation des erreurs.

**Valeurs manquantes** brut 31.29 % · nettoyé —

### `P_RADIUS_LIMIT` → Exclue

**Nom d’origine** `P_RADIUS_LIMIT` · **Nom après nettoyage** Exclue

Indique une éventuelle limite sur P_RADIUS. ±1 signale une borne, 0 une absence de drapeau. Vérifier le sens dans la référence du champ.

**Unité** code signé · **Origine** Drapeau de la source · **Rôle** Indicateurs _LIMIT non retenus

Constant à 0 ou < 100 cas non nuls, ou variable associée non conservée (section 4).

**Valeurs manquantes** brut 0.00 % · nettoyé —

### `P_PERIOD` → `planete_periode_jours`

**Nom d’origine** `P_PERIOD` · **Nom après nettoyage** `planete_periode_jours`

Durée d'une révolution autour de l'étoile. Reliée au demi-grand axe et à la masse totale par la troisième loi de Kepler.

**Unité** jours · **Origine** Paramètre orbital · **Rôle** variable

Valeurs nulles ou négatives mises à manquant.

**Valeurs manquantes** brut 4.45 % · nettoyé 0.77 %

### `P_PERIOD_ERROR_MIN` → Exclue

**Nom d’origine** `P_PERIOD_ERROR_MIN` · **Nom après nettoyage** Exclue

Incertitude inférieure, généralement signée négativement, autour de P_PERIOD, dans la même unité. Vérifier l'intervalle de confiance dans la publication.

**Unité** jours · **Origine** Incertitude de la source · **Rôle** Erreurs de mesure

Incertitude asymétrique réservée à l'audit et à la propagation des erreurs.

**Valeurs manquantes** brut 13.00 % · nettoyé —

### `P_PERIOD_ERROR_MAX` → Exclue

**Nom d’origine** `P_PERIOD_ERROR_MAX` · **Nom après nettoyage** Exclue

Incertitude supérieure, généralement positive, autour de P_PERIOD, dans la même unité. Vérifier l'intervalle de confiance dans la publication.

**Unité** jours · **Origine** Incertitude de la source · **Rôle** Erreurs de mesure

Incertitude asymétrique réservée à l'audit et à la propagation des erreurs.

**Valeurs manquantes** brut 13.00 % · nettoyé —

### `P_PERIOD_LIMIT` → Exclue

**Nom d’origine** `P_PERIOD_LIMIT` · **Nom après nettoyage** Exclue

Indique une éventuelle limite sur P_PERIOD. ±1 signale une borne, 0 une absence de drapeau. Vérifier le sens dans la référence du champ.

**Unité** code signé · **Origine** Drapeau de la source · **Rôle** Indicateurs _LIMIT non retenus

Constant à 0 ou < 100 cas non nuls, ou variable associée non conservée (section 4).

**Valeurs manquantes** brut 0.00 % · nettoyé —

### `P_SEMI_MAJOR_AXIS` → `planete_demi_grand_axe_ua`

**Nom d’origine** `P_SEMI_MAJOR_AXIS` · **Nom après nettoyage** `planete_demi_grand_axe_ua`

Demi-grand axe a, échelle géométrique de l'ellipse. Égal à la distance étoile–planète sur une orbite circulaire.

**Unité** UA · **Origine** Paramètre orbital · **Rôle** variable

Valeurs nulles ou négatives mises à manquant.

**Valeurs manquantes** brut 0.07 % · nettoyé 0.00 %

### `P_SEMI_MAJOR_AXIS_ERROR_MIN` → Exclue

**Nom d’origine** `P_SEMI_MAJOR_AXIS_ERROR_MIN` · **Nom après nettoyage** Exclue

Incertitude inférieure, généralement signée négativement, autour de P_SEMI_MAJOR_AXIS, dans la même unité. Vérifier l'intervalle de confiance dans la publication.

**Unité** UA · **Origine** Incertitude de la source · **Rôle** Erreurs de mesure

Incertitude asymétrique réservée à l'audit et à la propagation des erreurs.

**Valeurs manquantes** brut 51.83 % · nettoyé —

### `P_SEMI_MAJOR_AXIS_ERROR_MAX` → Exclue

**Nom d’origine** `P_SEMI_MAJOR_AXIS_ERROR_MAX` · **Nom après nettoyage** Exclue

Incertitude supérieure, généralement positive, autour de P_SEMI_MAJOR_AXIS, dans la même unité. Vérifier l'intervalle de confiance dans la publication.

**Unité** UA · **Origine** Incertitude de la source · **Rôle** Erreurs de mesure

Incertitude asymétrique réservée à l'audit et à la propagation des erreurs.

**Valeurs manquantes** brut 51.83 % · nettoyé —

### `P_SEMI_MAJOR_AXIS_LIMIT` → Exclue

**Nom d’origine** `P_SEMI_MAJOR_AXIS_LIMIT` · **Nom après nettoyage** Exclue

Indique une éventuelle limite sur P_SEMI_MAJOR_AXIS. ±1 signale une borne, 0 une absence de drapeau. Vérifier le sens dans la référence du champ.

**Unité** code signé · **Origine** Drapeau de la source · **Rôle** Indicateurs _LIMIT non retenus

Constant à 0 ou < 100 cas non nuls, ou variable associée non conservée (section 4).

**Valeurs manquantes** brut 0.00 % · nettoyé —

### `P_ECCENTRICITY` → `planete_excentricite`

**Nom d’origine** `P_ECCENTRICITY` · **Nom après nettoyage** `planete_excentricite`

Excentricité e. 0 pour un cercle, entre 0 et 1 pour une ellipse. Zéro peut être fixé dans l'ajustement.

**Unité** sans unité · **Origine** Paramètre orbital · **Rôle** variable

Valeurs hors de [0, 1[ mises à manquant.

**Valeurs manquantes** brut 13.88 % · nettoyé 10.34 %

### `P_ECCENTRICITY_ERROR_MIN` → Exclue

**Nom d’origine** `P_ECCENTRICITY_ERROR_MIN` · **Nom après nettoyage** Exclue

Incertitude inférieure, généralement signée négativement, autour de P_ECCENTRICITY, dans la même unité. Vérifier l'intervalle de confiance dans la publication.

**Unité** sans unité · **Origine** Incertitude de la source · **Rôle** Erreurs de mesure

Incertitude asymétrique réservée à l'audit et à la propagation des erreurs.

**Valeurs manquantes** brut 71.16 % · nettoyé —

### `P_ECCENTRICITY_ERROR_MAX` → Exclue

**Nom d’origine** `P_ECCENTRICITY_ERROR_MAX` · **Nom après nettoyage** Exclue

Incertitude supérieure, généralement positive, autour de P_ECCENTRICITY, dans la même unité. Vérifier l'intervalle de confiance dans la publication.

**Unité** sans unité · **Origine** Incertitude de la source · **Rôle** Erreurs de mesure

Incertitude asymétrique réservée à l'audit et à la propagation des erreurs.

**Valeurs manquantes** brut 71.16 % · nettoyé —

### `P_ECCENTRICITY_LIMIT` → `excentricite_est_une_borne`

**Nom d’origine** `P_ECCENTRICITY_LIMIT` · **Nom après nettoyage** `excentricite_est_une_borne`

Indique une éventuelle limite sur P_ECCENTRICITY. ±1 signale une borne, 0 une absence de drapeau. Vérifier le sens dans la référence du champ.

**Unité** code signé · **Origine** Drapeau de la source · **Rôle** indicateur

Valeur absolue du drapeau source. 1 = borne signalée, 0 = aucune borne signalée, NA = drapeau indisponible.

**Valeurs manquantes** brut 0.00 % · nettoyé 0.00 %

### `P_INCLINATION` → Exclue

**Nom d’origine** `P_INCLINATION` · **Nom après nettoyage** Exclue

Inclinaison sur la ligne de visée au sens orbital usuel. Une orbite vue par la tranche est proche de 90°.

**Unité** degrés · **Origine** Paramètre orbital · **Rôle** Hors du périmètre du modèle

23,4 % de NaN, non saisissable dans l'application et sans lien avec les critères d'habitabilité du HWC.

**Valeurs manquantes** brut 23.41 % · nettoyé —

### `P_INCLINATION_ERROR_MIN` → Exclue

**Nom d’origine** `P_INCLINATION_ERROR_MIN` · **Nom après nettoyage** Exclue

Incertitude inférieure, généralement signée négativement, autour de P_INCLINATION, dans la même unité. Vérifier l'intervalle de confiance dans la publication.

**Unité** degrés · **Origine** Incertitude de la source · **Rôle** Erreurs de mesure

Incertitude asymétrique réservée à l'audit et à la propagation des erreurs.

**Valeurs manquantes** brut 69.28 % · nettoyé —

### `P_INCLINATION_ERROR_MAX` → Exclue

**Nom d’origine** `P_INCLINATION_ERROR_MAX` · **Nom après nettoyage** Exclue

Incertitude supérieure, généralement positive, autour de P_INCLINATION, dans la même unité. Vérifier l'intervalle de confiance dans la publication.

**Unité** degrés · **Origine** Incertitude de la source · **Rôle** Erreurs de mesure

Incertitude asymétrique réservée à l'audit et à la propagation des erreurs.

**Valeurs manquantes** brut 69.32 % · nettoyé —

### `P_INCLINATION_LIMIT` → Exclue

**Nom d’origine** `P_INCLINATION_LIMIT` · **Nom après nettoyage** Exclue

Indique une éventuelle limite sur P_INCLINATION. ±1 signale une borne, 0 une absence de drapeau. Vérifier le sens dans la référence du champ.

**Unité** code signé · **Origine** Drapeau de la source · **Rôle** Indicateurs _LIMIT non retenus

Constant à 0 ou < 100 cas non nuls, ou variable associée non conservée (section 4).

**Valeurs manquantes** brut 0.00 % · nettoyé —

### `P_OMEGA` → Exclue

**Nom d’origine** `P_OMEGA` · **Nom après nettoyage** Exclue

Argument du périastre ω, angle dans le plan orbital. Pour réutiliser la valeur, vérifier la convention planète/étoile de la référence.

**Unité** degrés · **Origine** Paramètre orbital · **Rôle** Hors du périmètre du modèle

Argument du périastre : 70,4 % de NaN, sans lien avec l'habitabilité.

**Valeurs manquantes** brut 70.37 % · nettoyé —

### `P_OMEGA_ERROR_MIN` → Exclue

**Nom d’origine** `P_OMEGA_ERROR_MIN` · **Nom après nettoyage** Exclue

Incertitude inférieure, généralement signée négativement, autour de P_OMEGA, dans la même unité. Vérifier l'intervalle de confiance dans la publication.

**Unité** degrés · **Origine** Incertitude de la source · **Rôle** Erreurs de mesure

Incertitude asymétrique réservée à l'audit et à la propagation des erreurs.

**Valeurs manquantes** brut 72.76 % · nettoyé —

### `P_OMEGA_ERROR_MAX` → Exclue

**Nom d’origine** `P_OMEGA_ERROR_MAX` · **Nom après nettoyage** Exclue

Incertitude supérieure, généralement positive, autour de P_OMEGA, dans la même unité. Vérifier l'intervalle de confiance dans la publication.

**Unité** degrés · **Origine** Incertitude de la source · **Rôle** Erreurs de mesure

Incertitude asymétrique réservée à l'audit et à la propagation des erreurs.

**Valeurs manquantes** brut 72.76 % · nettoyé —

### `P_OMEGA_LIMIT` → Exclue

**Nom d’origine** `P_OMEGA_LIMIT` · **Nom après nettoyage** Exclue

Indique une éventuelle limite sur P_OMEGA. ±1 signale une borne, 0 une absence de drapeau. Vérifier le sens dans la référence du champ.

**Unité** code signé · **Origine** Drapeau de la source · **Rôle** Indicateurs _LIMIT non retenus

Constant à 0 ou < 100 cas non nuls, ou variable associée non conservée (section 4).

**Valeurs manquantes** brut 0.00 % · nettoyé —

### `S_NAME` → `etoile_nom`

**Nom d’origine** `S_NAME` · **Nom après nettoyage** `etoile_nom`

Nom de l'étoile hôte. Toutes les planètes d'un même nom sont affectées au même jeu ou pli.

**Unité** — · **Origine** Métadonnée · **Rôle** identifiant / groupe

Conservée avec typage explicite et nettoyage des textes.

**Valeurs manquantes** brut 0.00 % · nettoyé 0.00 %

### `S_NAME_HD` → Exclue

**Nom d’origine** `S_NAME_HD` · **Nom après nettoyage** Exclue

Identifiant du catalogue Henry Draper.

**Unité** — · **Origine** Métadonnée · **Rôle** Identifiants & métadonnées

Identifiant secondaire (catalogue HD), 82,7 % de NaN.

**Valeurs manquantes** brut 82.66 % · nettoyé —

### `S_NAME_HIP` → Exclue

**Nom d’origine** `S_NAME_HIP` · **Nom après nettoyage** Exclue

Identifiant du catalogue Hipparcos.

**Unité** — · **Origine** Métadonnée · **Rôle** Identifiants & métadonnées

Identifiant secondaire (catalogue Hipparcos), 81,8 % de NaN.

**Valeurs manquantes** brut 81.78 % · nettoyé —

### `S_TYPE` → Exclue

**Nom d’origine** `S_TYPE` · **Nom après nettoyage** Exclue

Type spectral détaillé, éventuellement avec sous-type et classe de luminosité. Exemple G2 V.

**Unité** — · **Origine** Classification stellaire publiée · **Rôle** Hors du périmètre du modèle

Type spectral brut : 63,9 % de NaN, redondant avec S_TYPE_TEMP (complet à 96,5 %).

**Valeurs manquantes** brut 63.90 % · nettoyé —

### `S_RA` → Exclue

**Nom d’origine** `S_RA` · **Nom après nettoyage** Exclue

Ascension droite en degrés décimaux, coordonnée céleste analogue à une longitude.

**Unité** degrés · **Origine** Astrométrie · **Rôle** Identifiants & métadonnées

Ascension droite : position dans le ciel, risque d'apprendre la géométrie des relevés (ex. champ de Kepler).

**Valeurs manquantes** brut 0.00 % · nettoyé —

### `S_DEC` → Exclue

**Nom d’origine** `S_DEC` · **Nom après nettoyage** Exclue

Déclinaison signée en degrés décimaux, analogue à une latitude céleste.

**Unité** degrés · **Origine** Astrométrie · **Rôle** Identifiants & métadonnées

Déclinaison : position dans le ciel, risque d'apprendre la géométrie des relevés (ex. champ de Kepler).

**Valeurs manquantes** brut 0.00 % · nettoyé —

### `S_RA_STR` → Exclue

**Nom d’origine** `S_RA_STR` · **Nom après nettoyage** Exclue

Ascension droite sexagésimale avec marqueurs d'unités. 1 h correspond à 15°.

**Unité** h min s · **Origine** Astrométrie formatée · **Rôle** Identifiants & métadonnées

Coordonnée céleste en texte : identifiant de position, pas une propriété physique.

**Valeurs manquantes** brut 0.00 % · nettoyé —

### `S_DEC_STR` → Exclue

**Nom d’origine** `S_DEC_STR` · **Nom après nettoyage** Exclue

Déclinaison sexagésimale signée avec marqueurs d'unités.

**Unité** ° ′ ″ · **Origine** Astrométrie formatée · **Rôle** Identifiants & métadonnées

Coordonnée céleste en texte : identifiant de position, pas une propriété physique.

**Valeurs manquantes** brut 0.00 % · nettoyé —

### `S_MAG` → Exclue

**Nom d’origine** `S_MAG` · **Nom après nettoyage** Exclue

Magnitude stellaire apparente. La documentation PHL historique ne précise pas la bande de ce champ. Vérifier avant conversion en flux.

**Unité** mag · **Origine** Photométrie · **Rôle** Hors du périmètre du modèle

Éclat apparent lié à la détectabilité depuis la Terre.

**Valeurs manquantes** brut 3.91 % · nettoyé —

### `S_MAG_ERROR_MIN` → Exclue

**Nom d’origine** `S_MAG_ERROR_MIN` · **Nom après nettoyage** Exclue

Incertitude inférieure, généralement signée négativement, autour de S_MAG, dans la même unité. Vérifier l'intervalle de confiance dans la publication.

**Unité** mag · **Origine** Incertitude de la source · **Rôle** Erreurs de mesure

Incertitude asymétrique réservée à l'audit et à la propagation des erreurs.

**Valeurs manquantes** brut 4.16 % · nettoyé —

### `S_MAG_ERROR_MAX` → Exclue

**Nom d’origine** `S_MAG_ERROR_MAX` · **Nom après nettoyage** Exclue

Incertitude supérieure, généralement positive, autour de S_MAG, dans la même unité. Vérifier l'intervalle de confiance dans la publication.

**Unité** mag · **Origine** Incertitude de la source · **Rôle** Erreurs de mesure

Incertitude asymétrique réservée à l'audit et à la propagation des erreurs.

**Valeurs manquantes** brut 4.05 % · nettoyé —

### `S_DISTANCE` → Exclue

**Nom d’origine** `S_DISTANCE` · **Nom après nettoyage** Exclue

Distance entre la Terre et le système, souvent obtenue par parallaxe. 1 pc vaut environ 3,26 années-lumière. Les tableaux résumés du HWC utilisent des années-lumière.

**Unité** pc · **Origine** Astrométrie · **Rôle** Biais d'observation

Distance à la Terre : effet de sélection (les vitesses radiales ciblent des naines M proches) ; sans rapport avec l'habitabilité intrinsèque d'une planète saisie dans l'application.

**Valeurs manquantes** brut 0.38 % · nettoyé —

### `S_DISTANCE_ERROR_MIN` → Exclue

**Nom d’origine** `S_DISTANCE_ERROR_MIN` · **Nom après nettoyage** Exclue

Incertitude inférieure, généralement signée négativement, autour de S_DISTANCE, dans la même unité. Vérifier l'intervalle de confiance dans la publication.

**Unité** pc · **Origine** Incertitude de la source · **Rôle** Erreurs de mesure

Incertitude asymétrique réservée à l'audit et à la propagation des erreurs.

**Valeurs manquantes** brut 2.27 % · nettoyé —

### `S_DISTANCE_ERROR_MAX` → Exclue

**Nom d’origine** `S_DISTANCE_ERROR_MAX` · **Nom après nettoyage** Exclue

Incertitude supérieure, généralement positive, autour de S_DISTANCE, dans la même unité. Vérifier l'intervalle de confiance dans la publication.

**Unité** pc · **Origine** Incertitude de la source · **Rôle** Erreurs de mesure

Incertitude asymétrique réservée à l'audit et à la propagation des erreurs.

**Valeurs manquantes** brut 2.27 % · nettoyé —

### `S_TEMPERATURE` → `etoile_temperature_k`

**Nom d’origine** `S_TEMPERATURE` · **Nom après nettoyage** `etoile_temperature_k`

Température effective photosphérique. Elle décrit le rayonnement de l'étoile et intervient dans la dépendance spectrale des limites climatiques.

**Unité** K · **Origine** Paramètre stellaire inféré · **Rôle** variable

Valeurs nulles ou négatives mises à manquant.

**Valeurs manquantes** brut 3.91 % · nettoyé 0.00 %

### `S_TEMPERATURE_ERROR_MIN` → Exclue

**Nom d’origine** `S_TEMPERATURE_ERROR_MIN` · **Nom après nettoyage** Exclue

Incertitude inférieure, généralement signée négativement, autour de S_TEMPERATURE, dans la même unité. Vérifier l'intervalle de confiance dans la publication.

**Unité** K · **Origine** Incertitude de la source · **Rôle** Erreurs de mesure

Incertitude asymétrique réservée à l'audit et à la propagation des erreurs.

**Valeurs manquantes** brut 7.73 % · nettoyé —

### `S_TEMPERATURE_ERROR_MAX` → Exclue

**Nom d’origine** `S_TEMPERATURE_ERROR_MAX` · **Nom après nettoyage** Exclue

Incertitude supérieure, généralement positive, autour de S_TEMPERATURE, dans la même unité. Vérifier l'intervalle de confiance dans la publication.

**Unité** K · **Origine** Incertitude de la source · **Rôle** Erreurs de mesure

Incertitude asymétrique réservée à l'audit et à la propagation des erreurs.

**Valeurs manquantes** brut 7.30 % · nettoyé —

### `S_TEMPERATURE_LIMIT` → Exclue

**Nom d’origine** `S_TEMPERATURE_LIMIT` · **Nom après nettoyage** Exclue

Indique une éventuelle limite sur S_TEMPERATURE. ±1 signale une borne, 0 une absence de drapeau. Vérifier le sens dans la référence du champ.

**Unité** code signé · **Origine** Drapeau de la source · **Rôle** Indicateurs _LIMIT non retenus

Constant à 0 ou < 100 cas non nuls, ou variable associée non conservée (section 4).

**Valeurs manquantes** brut 0.00 % · nettoyé —

### `S_MASS` → `etoile_masse_soleil`

**Nom d’origine** `S_MASS` · **Nom après nettoyage** `etoile_masse_soleil`

Masse de l'étoile hôte en unités solaires. Dépend de la source et souvent de modèles stellaires.

**Unité** M☉ · **Origine** Paramètre stellaire inféré · **Rôle** variable

Valeurs nulles ou négatives mises à manquant.

**Valeurs manquantes** brut 0.07 % · nettoyé 0.02 %

### `S_MASS_ERROR_MIN` → Exclue

**Nom d’origine** `S_MASS_ERROR_MIN` · **Nom après nettoyage** Exclue

Incertitude inférieure, généralement signée négativement, autour de S_MASS, dans la même unité. Vérifier l'intervalle de confiance dans la publication.

**Unité** M☉ · **Origine** Incertitude de la source · **Rôle** Erreurs de mesure

Incertitude asymétrique réservée à l'audit et à la propagation des erreurs.

**Valeurs manquantes** brut 5.20 % · nettoyé —

### `S_MASS_ERROR_MAX` → Exclue

**Nom d’origine** `S_MASS_ERROR_MAX` · **Nom après nettoyage** Exclue

Incertitude supérieure, généralement positive, autour de S_MASS, dans la même unité. Vérifier l'intervalle de confiance dans la publication.

**Unité** M☉ · **Origine** Incertitude de la source · **Rôle** Erreurs de mesure

Incertitude asymétrique réservée à l'audit et à la propagation des erreurs.

**Valeurs manquantes** brut 4.82 % · nettoyé —

### `S_MASS_LIMIT` → Exclue

**Nom d’origine** `S_MASS_LIMIT` · **Nom après nettoyage** Exclue

Indique une éventuelle limite sur S_MASS. ±1 signale une borne, 0 une absence de drapeau. Vérifier le sens dans la référence du champ.

**Unité** code signé · **Origine** Drapeau de la source · **Rôle** Indicateurs _LIMIT non retenus

Constant à 0 ou < 100 cas non nuls, ou variable associée non conservée (section 4).

**Valeurs manquantes** brut 0.00 % · nettoyé —

### `S_RADIUS` → `etoile_rayon_soleil`

**Nom d’origine** `S_RADIUS` · **Nom après nettoyage** `etoile_rayon_soleil`

Rayon de l'étoile en unités solaires. Son incertitude peut se propager au rayon planétaire de transit.

**Unité** R☉ · **Origine** Paramètre stellaire inféré · **Rôle** variable

Valeurs nulles ou négatives mises à manquant.

**Valeurs manquantes** brut 4.14 % · nettoyé 0.02 %

### `S_RADIUS_ERROR_MIN` → Exclue

**Nom d’origine** `S_RADIUS_ERROR_MIN` · **Nom après nettoyage** Exclue

Incertitude inférieure, généralement signée négativement, autour de S_RADIUS, dans la même unité. Vérifier l'intervalle de confiance dans la publication.

**Unité** R☉ · **Origine** Incertitude de la source · **Rôle** Erreurs de mesure

Incertitude asymétrique réservée à l'audit et à la propagation des erreurs.

**Valeurs manquantes** brut 7.38 % · nettoyé —

### `S_RADIUS_ERROR_MAX` → Exclue

**Nom d’origine** `S_RADIUS_ERROR_MAX` · **Nom après nettoyage** Exclue

Incertitude supérieure, généralement positive, autour de S_RADIUS, dans la même unité. Vérifier l'intervalle de confiance dans la publication.

**Unité** R☉ · **Origine** Incertitude de la source · **Rôle** Erreurs de mesure

Incertitude asymétrique réservée à l'audit et à la propagation des erreurs.

**Valeurs manquantes** brut 7.05 % · nettoyé —

### `S_RADIUS_LIMIT` → Exclue

**Nom d’origine** `S_RADIUS_LIMIT` · **Nom après nettoyage** Exclue

Indique une éventuelle limite sur S_RADIUS. ±1 signale une borne, 0 une absence de drapeau. Vérifier le sens dans la référence du champ.

**Unité** code signé · **Origine** Drapeau de la source · **Rôle** Indicateurs _LIMIT non retenus

Constant à 0 ou < 100 cas non nuls, ou variable associée non conservée (section 4).

**Valeurs manquantes** brut 0.00 % · nettoyé —

### `S_METALLICITY` → `etoile_metallicite_dex`

**Nom d’origine** `S_METALLICITY` · **Nom après nettoyage** `etoile_metallicite_dex`

Métallicité stellaire sur une échelle logarithmique relative au Soleil. Quand la référence donne [Fe/H], +0,3 dex correspond à environ deux fois le rapport Fe/H solaire. Vérifier [Fe/H] ou [M/H] dans la source.

**Unité** dex · **Origine** Spectroscopie ou estimation · **Rôle** variable

Valeur de +7,79 dex pour TOI-1408 mise à manquant après comparaison avec la référence de Korth et al. (2024).

**Valeurs manquantes** brut 7.73 % · nettoyé 3.71 %

### `S_METALLICITY_ERROR_MIN` → Exclue

**Nom d’origine** `S_METALLICITY_ERROR_MIN` · **Nom après nettoyage** Exclue

Incertitude inférieure, généralement signée négativement, autour de S_METALLICITY, dans la même unité. Vérifier l'intervalle de confiance dans la publication.

**Unité** dex · **Origine** Incertitude de la source · **Rôle** Erreurs de mesure

Incertitude asymétrique réservée à l'audit et à la propagation des erreurs.

**Valeurs manquantes** brut 13.18 % · nettoyé —

### `S_METALLICITY_ERROR_MAX` → Exclue

**Nom d’origine** `S_METALLICITY_ERROR_MAX` · **Nom après nettoyage** Exclue

Incertitude supérieure, généralement positive, autour de S_METALLICITY, dans la même unité. Vérifier l'intervalle de confiance dans la publication.

**Unité** dex · **Origine** Incertitude de la source · **Rôle** Erreurs de mesure

Incertitude asymétrique réservée à l'audit et à la propagation des erreurs.

**Valeurs manquantes** brut 13.18 % · nettoyé —

### `S_METALLICITY_LIMIT` → Exclue

**Nom d’origine** `S_METALLICITY_LIMIT` · **Nom après nettoyage** Exclue

Indique une éventuelle limite sur S_METALLICITY. ±1 signale une borne, 0 une absence de drapeau. Vérifier le sens dans la référence du champ.

**Unité** code signé · **Origine** Drapeau de la source · **Rôle** Indicateurs _LIMIT non retenus

Constant à 0 ou < 100 cas non nuls, ou variable associée non conservée (section 4).

**Valeurs manquantes** brut 0.00 % · nettoyé —

### `S_AGE` → `etoile_age_gyr`

**Nom d’origine** `S_AGE` · **Nom après nettoyage** `etoile_age_gyr`

Âge estimé de l'étoile en milliards d'années, parfois borné et incertain. Le nettoyage met les valeurs hors de [0, 13,8] Gyr à manquant.

**Unité** Gyr · **Origine** Estimation stellaire · **Rôle** variable

Valeurs hors de [0, 13,8] Gyr mises à manquant.

**Valeurs manquantes** brut 21.56 % · nettoyé 19.69 %

### `S_AGE_ERROR_MIN` → Exclue

**Nom d’origine** `S_AGE_ERROR_MIN` · **Nom après nettoyage** Exclue

Incertitude inférieure, généralement signée négativement, autour de S_AGE, dans la même unité. Vérifier l'intervalle de confiance dans la publication.

**Unité** Gyr · **Origine** Incertitude de la source · **Rôle** Erreurs de mesure

Incertitude asymétrique réservée à l'audit et à la propagation des erreurs.

**Valeurs manquantes** brut 26.04 % · nettoyé —

### `S_AGE_ERROR_MAX` → Exclue

**Nom d’origine** `S_AGE_ERROR_MAX` · **Nom après nettoyage** Exclue

Incertitude supérieure, généralement positive, autour de S_AGE, dans la même unité. Vérifier l'intervalle de confiance dans la publication.

**Unité** Gyr · **Origine** Incertitude de la source · **Rôle** Erreurs de mesure

Incertitude asymétrique réservée à l'audit et à la propagation des erreurs.

**Valeurs manquantes** brut 26.04 % · nettoyé —

### `S_AGE_LIMIT` → `age_est_une_borne`

**Nom d’origine** `S_AGE_LIMIT` · **Nom après nettoyage** `age_est_une_borne`

Indique une éventuelle limite sur S_AGE. ±1 signale une borne, 0 une absence de drapeau. Vérifier le sens dans la référence du champ.

**Unité** code signé · **Origine** Drapeau de la source · **Rôle** indicateur

Valeur absolue du drapeau source. 1 = borne signalée, 0 = aucune borne signalée, NA = drapeau indisponible.

**Valeurs manquantes** brut 0.00 % · nettoyé 0.00 %

### `S_LOG_LUM` → Exclue

**Nom d’origine** `S_LOG_LUM` · **Nom après nettoyage** Exclue

Logarithme décimal de L/L☉. Exemple : −1 signifie 0,1 L☉.

**Unité** dex, base 10 · **Origine** Paramètre stellaire dérivé · **Rôle** Redondance

Log10 de S_LUMINOSITY (Spearman = 1,0000, NB02).

**Valeurs manquantes** brut 4.20 % · nettoyé —

### `S_LOG_LUM_ERROR_MIN` → Exclue

**Nom d’origine** `S_LOG_LUM_ERROR_MIN` · **Nom après nettoyage** Exclue

Incertitude inférieure, généralement signée négativement, autour de S_LOG_LUM, dans la même unité. Vérifier l'intervalle de confiance dans la publication.

**Unité** dex, base 10 · **Origine** Incertitude de la source · **Rôle** Erreurs de mesure

Incertitude asymétrique réservée à l'audit et à la propagation des erreurs.

**Valeurs manquantes** brut 42.85 % · nettoyé —

### `S_LOG_LUM_ERROR_MAX` → Exclue

**Nom d’origine** `S_LOG_LUM_ERROR_MAX` · **Nom après nettoyage** Exclue

Incertitude supérieure, généralement positive, autour de S_LOG_LUM, dans la même unité. Vérifier l'intervalle de confiance dans la publication.

**Unité** dex, base 10 · **Origine** Incertitude de la source · **Rôle** Erreurs de mesure

Incertitude asymétrique réservée à l'audit et à la propagation des erreurs.

**Valeurs manquantes** brut 42.54 % · nettoyé —

### `S_LOG_LUM_LIMIT` → Exclue

**Nom d’origine** `S_LOG_LUM_LIMIT` · **Nom après nettoyage** Exclue

Indique une éventuelle limite sur S_LOG_LUM. ±1 signale une borne, 0 une absence de drapeau. Vérifier le sens dans la référence du champ.

**Unité** code signé · **Origine** Drapeau de la source · **Rôle** Indicateurs _LIMIT non retenus

Constant à 0 ou < 100 cas non nuls, ou variable associée non conservée (section 4).

**Valeurs manquantes** brut 0.00 % · nettoyé —

### `S_LOG_G` → Exclue

**Nom d’origine** `S_LOG_G` · **Nom après nettoyage** Exclue

Logarithme décimal de l'accélération de surface en cm/s². Relié à la masse et au rayon stellaires.

**Unité** dex, base 10 (cgs) · **Origine** Paramètre stellaire inféré · **Rôle** Redondance

Redondante avec la masse et le rayon de l'étoile (|rho| = 0,95 avec S_RADIUS, NB02).

**Valeurs manquantes** brut 4.39 % · nettoyé —

### `S_LOG_G_ERROR_MIN` → Exclue

**Nom d’origine** `S_LOG_G_ERROR_MIN` · **Nom après nettoyage** Exclue

Incertitude inférieure, généralement signée négativement, autour de S_LOG_G, dans la même unité. Vérifier l'intervalle de confiance dans la publication.

**Unité** dex, base 10 (cgs) · **Origine** Incertitude de la source · **Rôle** Erreurs de mesure

Incertitude asymétrique réservée à l'audit et à la propagation des erreurs.

**Valeurs manquantes** brut 7.52 % · nettoyé —

### `S_LOG_G_ERROR_MAX` → Exclue

**Nom d’origine** `S_LOG_G_ERROR_MAX` · **Nom après nettoyage** Exclue

Incertitude supérieure, généralement positive, autour de S_LOG_G, dans la même unité. Vérifier l'intervalle de confiance dans la publication.

**Unité** dex, base 10 (cgs) · **Origine** Incertitude de la source · **Rôle** Erreurs de mesure

Incertitude asymétrique réservée à l'audit et à la propagation des erreurs.

**Valeurs manquantes** brut 7.52 % · nettoyé —

### `S_LOG_G_LIMIT` → Exclue

**Nom d’origine** `S_LOG_G_LIMIT` · **Nom après nettoyage** Exclue

Indique une éventuelle limite sur S_LOG_G. ±1 signale une borne, 0 une absence de drapeau. Vérifier le sens dans la référence du champ.

**Unité** code signé · **Origine** Drapeau de la source · **Rôle** Indicateurs _LIMIT non retenus

Constant à 0 ou < 100 cas non nuls, ou variable associée non conservée (section 4).

**Valeurs manquantes** brut 0.00 % · nettoyé —

### `P_ESCAPE` → `planete_vitesse_liberation_terre`

**Nom d’origine** `P_ESCAPE` · **Nom après nettoyage** `planete_vitesse_liberation_terre`

Vitesse de libération de surface relative à la Terre, théoriquement √(M/R) en unités terrestres.

**Unité** v_esc,⊕ · **Origine** Calcul PHL · **Rôle** variable dérivée

Valeurs nulles ou négatives mises à manquant.

**Valeurs manquantes** brut 0.13 % · nettoyé 0.00 %

### `P_POTENTIAL` → Exclue

**Nom d’origine** `P_POTENTIAL` · **Nom après nettoyage** Exclue

Potentiel gravitationnel de surface exprimé relativement à celui de la Terre. Le rapport de modules varie comme M/R et comme le carré de la vitesse de libération relative.

**Unité** |Φ⊕| · **Origine** Calcul PHL · **Rôle** Redondance

Potentiel gravitationnel de surface, proportionnel au carré de la vitesse de libération à conventions cohérentes.

**Valeurs manquantes** brut 0.13 % · nettoyé —

### `P_GRAVITY` → `planete_gravite_terre`

**Nom d’origine** `P_GRAVITY` · **Nom après nettoyage** `planete_gravite_terre`

Accélération de gravité de surface en unités terrestres. En approximation sphérique, g/g⊕ = M/R² avec M et R relatifs.

**Unité** g⊕ · **Origine** Calcul PHL · **Rôle** variable dérivée

Valeurs nulles ou négatives mises à manquant.

**Valeurs manquantes** brut 0.13 % · nettoyé 0.00 %

### `P_DENSITY` → `planete_densite_terre`

**Nom d’origine** `P_DENSITY` · **Nom après nettoyage** `planete_densite_terre`

Densité moyenne en unités terrestres, attendue proche de M/R³. Dépend de la provenance des deux valeurs. 1 ρ⊕ vaut environ 5,5 g/cm³.

**Unité** ρ⊕ · **Origine** Calcul PHL · **Rôle** variable dérivée

Valeurs nulles ou négatives mises à manquant.

**Valeurs manquantes** brut 0.13 % · nettoyé 0.00 %

### `P_HILL_SPHERE` → Exclue

**Nom d’origine** `P_HILL_SPHERE` · **Nom après nettoyage** Exclue

Taille caractéristique de la région dominée par la gravité planétaire face aux marées stellaires. Dépend des masses et de l'orbite.

**Unité** UA · **Origine** Calcul PHL · **Rôle** Redondance

Rayon de la sphère de Hill : calculable à partir de P_MASS, S_MASS et P_SEMI_MAJOR_AXIS.

**Valeurs manquantes** brut 0.21 % · nettoyé —

### `P_DISTANCE` → Exclue

**Nom d’origine** `P_DISTANCE` · **Nom après nettoyage** Exclue

Distance orbitale moyenne à l'étoile selon la convention du catalogue. Sur une ellipse, une moyenne temporelle n'est pas en général le demi-grand axe.

**Unité** UA · **Origine** Calcul PHL · **Rôle** Redondance

Distance orbitale moyenne dérivée du demi-grand axe et de l'excentricité.

**Valeurs manquantes** brut 0.07 % · nettoyé —

### `P_PERIASTRON` → Exclue

**Nom d’origine** `P_PERIASTRON` · **Nom après nettoyage** Exclue

Distance minimale à l'étoile, a(1−e) pour une orbite képlérienne.

**Unité** UA · **Origine** Calcul PHL · **Rôle** Redondance

Distance au périastre dérivée de l'orbite.

**Valeurs manquantes** brut 0.07 % · nettoyé —

### `P_APASTRON` → Exclue

**Nom d’origine** `P_APASTRON` · **Nom après nettoyage** Exclue

Distance maximale à l'étoile, a(1+e) pour une orbite képlérienne.

**Unité** UA · **Origine** Calcul PHL · **Rôle** Redondance

Distance à l'apoastre dérivée de l'orbite.

**Valeurs manquantes** brut 0.07 % · nettoyé —

### `P_DISTANCE_EFF` → Exclue

**Nom d’origine** `P_DISTANCE_EFF` · **Nom après nettoyage** Exclue

Distance thermique effective à l'étoile dans le modèle PHL. Vérifier la moyenne utilisée avant de la remplacer par a.

**Unité** UA · **Origine** Calcul PHL · **Rôle** Redondance

Distance thermique effective dérivée de l'orbite.

**Valeurs manquantes** brut 0.07 % · nettoyé —

### `P_FLUX` → `planete_flux_recu_terre`

**Nom d’origine** `P_FLUX` · **Nom après nettoyage** `planete_flux_recu_terre`

Flux stellaire incident moyen rapporté à celui reçu par la Terre. 1 S⊕ vaut environ 1 361 W/m². Pour e=0, S/S⊕ = (L/L☉)/a² avec a en UA.

**Unité** S⊕ · **Origine** Calcul PHL · **Rôle** variable

Valeurs nulles ou négatives mises à manquant.

**Valeurs manquantes** brut 4.18 % · nettoyé 0.00 %

### `P_FLUX_MIN` → Exclue

**Nom d’origine** `P_FLUX_MIN` · **Nom après nettoyage** Exclue

Minimum de flux sur l'orbite, typiquement à l'apoastre. Extrême orbital.

**Unité** S⊕ · **Origine** Calcul PHL · **Rôle** Redondance

Variante de P_FLUX au point extrême de l'orbite excentrique ; on garde P_FLUX.

**Valeurs manquantes** brut 4.18 % · nettoyé —

### `P_FLUX_MAX` → Exclue

**Nom d’origine** `P_FLUX_MAX` · **Nom après nettoyage** Exclue

Maximum de flux sur l'orbite, typiquement au périastre. Extrême orbital.

**Unité** S⊕ · **Origine** Calcul PHL · **Rôle** Redondance

Variante de P_FLUX au point extrême de l'orbite excentrique ; on garde P_FLUX.

**Valeurs manquantes** brut 4.18 % · nettoyé —

### `P_TEMP_EQUIL` → `planete_temp_equilibre_k`

**Nom d’origine** `P_TEMP_EQUIL` · **Nom après nettoyage** `planete_temp_equilibre_k`

Température d'équilibre radiatif avec albédo de Bond 0,3 selon le glossaire PHL historique et hypothèse de redistribution, sans effet de serre. La température d'équilibre moyenne dépend de la convention orbitale.

**Unité** K · **Origine** Modèle PHL · **Rôle** variable dérivée

Valeurs nulles ou négatives mises à manquant.

**Valeurs manquantes** brut 4.18 % · nettoyé 0.00 %

### `P_TEMP_EQUIL_MIN` → Exclue

**Nom d’origine** `P_TEMP_EQUIL_MIN` · **Nom après nettoyage** Exclue

Minimum orbital de température d'équilibre modélisée.

**Unité** K · **Origine** Modèle PHL · **Rôle** Redondance

Variante de P_TEMP_EQUIL liée à l'excentricité ; on garde P_TEMP_EQUIL.

**Valeurs manquantes** brut 4.18 % · nettoyé —

### `P_TEMP_EQUIL_MAX` → Exclue

**Nom d’origine** `P_TEMP_EQUIL_MAX` · **Nom après nettoyage** Exclue

Maximum orbital de température d'équilibre modélisée.

**Unité** K · **Origine** Modèle PHL · **Rôle** Redondance

Variante de P_TEMP_EQUIL liée à l'excentricité ; on garde P_TEMP_EQUIL.

**Valeurs manquantes** brut 4.18 % · nettoyé —

### `P_TEMP_SURF` → Exclue

**Nom d’origine** `P_TEMP_SURF` · **Nom après nettoyage** Exclue

Température de surface estimée sous hypothèse d'albédo et d'effet de serre terrestres. La température réelle peut différer fortement.

**Unité** K · **Origine** Modèle PHL · **Rôle** Leakage (lié à la cible)

Température de surface modélisée avec effet de serre : modélisée sous hypothèse d’atmosphère terrestre et réservée à l’audit.

**Valeurs manquantes** brut 56.40 % · nettoyé —

### `P_TEMP_SURF_MIN` → Exclue

**Nom d’origine** `P_TEMP_SURF_MIN` · **Nom après nettoyage** Exclue

Minimum orbital de la température de surface estimée sous les hypothèses du PHL.

**Unité** K · **Origine** Modèle PHL · **Rôle** Leakage (lié à la cible)

Minimum orbital de la température de surface modélisée (même logique que P_TEMP_SURF).

**Valeurs manquantes** brut 4.18 % · nettoyé —

### `P_TEMP_SURF_MAX` → Exclue

**Nom d’origine** `P_TEMP_SURF_MAX` · **Nom après nettoyage** Exclue

Maximum orbital de la température de surface estimée sous les hypothèses du PHL.

**Unité** K · **Origine** Modèle PHL · **Rôle** Leakage (lié à la cible)

Maximum orbital de la température de surface modélisée (même logique que P_TEMP_SURF).

**Valeurs manquantes** brut 4.18 % · nettoyé —

### `P_TYPE` → Exclue

**Nom d’origine** `P_TYPE` · **Nom après nettoyage** Exclue

Classe de taille déduite de la masse ou du rayon. Terran, Superterran et autres libellés ne donnent pas une composition mesurée.

**Unité** — · **Origine** Classification PHL · **Rôle** Leakage (lié à la cible)

Classe masse/rayon (Terran, Superterran...) calculée par le catalogue ; reproduit la séparation classe 1 / classe 2 (NB02).

**Valeurs manquantes** brut 0.13 % · nettoyé —

### `S_TYPE_TEMP` → `etoile_type_spectral`

**Nom d’origine** `S_TYPE_TEMP` · **Nom après nettoyage** `etoile_type_spectral`

Type stellaire simplifié, par exemple M, K, G ou F. Les objets particuliers peuvent avoir leurs propres codes.

**Unité** — · **Origine** Classification PHL · **Rôle** catégorielle

Conservée avec typage explicite et nettoyage des textes.

**Valeurs manquantes** brut 3.46 % · nettoyé 0.02 %

### `S_RA_TXT` → Exclue

**Nom d’origine** `S_RA_TXT` · **Nom après nettoyage** Exclue

Ascension droite sexagésimale en texte à composantes espacées.

**Unité** h min s · **Origine** Astrométrie formatée · **Rôle** Identifiants & métadonnées

Coordonnée céleste en texte : identifiant de position, pas une propriété physique.

**Valeurs manquantes** brut 0.00 % · nettoyé —

### `S_DEC_TXT` → Exclue

**Nom d’origine** `S_DEC_TXT` · **Nom après nettoyage** Exclue

Déclinaison sexagésimale signée à composantes espacées.

**Unité** ° ′ ″ · **Origine** Astrométrie formatée · **Rôle** Identifiants & métadonnées

Coordonnée céleste en texte : identifiant de position, pas une propriété physique.

**Valeurs manquantes** brut 0.00 % · nettoyé —

### `S_LUMINOSITY` → `etoile_luminosite_soleil`

**Nom d’origine** `S_LUMINOSITY` · **Nom après nettoyage** `etoile_luminosite_soleil`

Luminosité bolométrique relative au Soleil. L = 10^S_LOG_LUM en unités solaires lorsque les deux champs correspondent.

**Unité** L☉ · **Origine** Calcul ou estimation · **Rôle** variable

Valeurs nulles ou négatives mises à manquant.

**Valeurs manquantes** brut 4.16 % · nettoyé 0.00 %

### `S_HZ_OPT_MIN` → Exclue

**Nom d’origine** `S_HZ_OPT_MIN` · **Nom après nettoyage** Exclue

Distance du bord interne (côté chaud) de la zone habitable optimiste de l'étoile.

**Unité** UA · **Origine** Modèle PHL · **Rôle** Leakage (lié à la cible)

Borne de la zone habitable de l'étoile : sert directement à calculer P_HABZONE_* et donc P_HABITABLE.

**Valeurs manquantes** brut 4.16 % · nettoyé —

### `S_HZ_OPT_MAX` → Exclue

**Nom d’origine** `S_HZ_OPT_MAX` · **Nom après nettoyage** Exclue

Distance du bord externe (côté froid) de la zone habitable optimiste de l'étoile.

**Unité** UA · **Origine** Modèle PHL · **Rôle** Leakage (lié à la cible)

Borne de la zone habitable de l'étoile : sert directement à calculer P_HABZONE_* et donc P_HABITABLE.

**Valeurs manquantes** brut 4.16 % · nettoyé —

### `S_HZ_CON_MIN` → Exclue

**Nom d’origine** `S_HZ_CON_MIN` · **Nom après nettoyage** Exclue

Distance du bord interne (côté chaud) de la zone habitable conservatrice de référence de l'étoile.

**Unité** UA · **Origine** Modèle PHL · **Rôle** Leakage (lié à la cible)

Borne de la zone habitable de l'étoile : sert directement à calculer P_HABZONE_* et donc P_HABITABLE.

**Valeurs manquantes** brut 4.16 % · nettoyé —

### `S_HZ_CON_MAX` → Exclue

**Nom d’origine** `S_HZ_CON_MAX` · **Nom après nettoyage** Exclue

Distance du bord externe (côté froid) de la zone habitable conservatrice de référence de l'étoile.

**Unité** UA · **Origine** Modèle PHL · **Rôle** Leakage (lié à la cible)

Borne de la zone habitable de l'étoile : sert directement à calculer P_HABZONE_* et donc P_HABITABLE.

**Valeurs manquantes** brut 4.16 % · nettoyé —

### `S_HZ_CON0_MIN` → Exclue

**Nom d’origine** `S_HZ_CON0_MIN` · **Nom après nettoyage** Exclue

Distance du bord interne (côté chaud) de la zone habitable conservatrice pour 0,1 M⊕ de l'étoile.

**Unité** UA · **Origine** Modèle PHL · **Rôle** Leakage (lié à la cible)

Borne de la zone habitable de l'étoile : sert directement à calculer P_HABZONE_* et donc P_HABITABLE.

**Valeurs manquantes** brut 4.16 % · nettoyé —

### `S_HZ_CON0_MAX` → Exclue

**Nom d’origine** `S_HZ_CON0_MAX` · **Nom après nettoyage** Exclue

Distance du bord externe (côté froid) de la zone habitable conservatrice pour 0,1 M⊕ de l'étoile.

**Unité** UA · **Origine** Modèle PHL · **Rôle** Leakage (lié à la cible)

Borne de la zone habitable de l'étoile : sert directement à calculer P_HABZONE_* et donc P_HABITABLE.

**Valeurs manquantes** brut 4.16 % · nettoyé —

### `S_HZ_CON1_MIN` → Exclue

**Nom d’origine** `S_HZ_CON1_MIN` · **Nom après nettoyage** Exclue

Distance du bord interne (côté chaud) de la zone habitable conservatrice pour 5 M⊕ de l'étoile.

**Unité** UA · **Origine** Modèle PHL · **Rôle** Leakage (lié à la cible)

Borne de la zone habitable de l'étoile : sert directement à calculer P_HABZONE_* et donc P_HABITABLE.

**Valeurs manquantes** brut 4.16 % · nettoyé —

### `S_HZ_CON1_MAX` → Exclue

**Nom d’origine** `S_HZ_CON1_MAX` · **Nom après nettoyage** Exclue

Distance du bord externe (côté froid) de la zone habitable conservatrice pour 5 M⊕ de l'étoile.

**Unité** UA · **Origine** Modèle PHL · **Rôle** Leakage (lié à la cible)

Borne de la zone habitable de l'étoile : sert directement à calculer P_HABZONE_* et donc P_HABITABLE.

**Valeurs manquantes** brut 4.16 % · nettoyé —

### `S_SNOW_LINE` → Exclue

**Nom d’origine** `S_SNOW_LINE` · **Nom après nettoyage** Exclue

Distance estimée de la ligne de condensation des glaces. Dépend du modèle thermique adopté.

**Unité** UA · **Origine** Modèle PHL · **Rôle** Redondance

Ligne des glaces modélisée, fortement corrélée à la luminosité dans cet instantané.

**Valeurs manquantes** brut 4.16 % · nettoyé —

### `S_ABIO_ZONE` → Exclue

**Nom d’origine** `S_ABIO_ZONE` · **Nom après nettoyage** Exclue

Bord externe modélisé d'une zone d'abiogenèse liée au rayonnement nécessaire à certaines réactions. Ne constitue pas un indicateur de vie.

**Unité** UA · **Origine** Modèle PHL · **Rôle** Leakage (lié à la cible)

Bord externe de la zone d'abiogenèse : zone stellaire dérivée, proche de la définition de la zone habitable.

**Valeurs manquantes** brut 3.98 % · nettoyé —

### `S_TIDAL_LOCK` → Exclue

**Nom d’origine** `S_TIDAL_LOCK` · **Nom après nettoyage** Exclue

Bord externe modélisé de la région où un verrouillage des marées est envisagé. Dépend des hypothèses d'évolution orbitale et de dissipation.

**Unité** UA · **Origine** Modèle PHL · **Rôle** Redondance

Bord de la zone de verrouillage gravitationnel modélisée, dépendant d'hypothèses de marées.

**Valeurs manquantes** brut 0.07 % · nettoyé —

### `P_HABZONE_OPT` → Exclue

**Nom d’origine** `P_HABZONE_OPT` · **Nom après nettoyage** Exclue

1 = appartenance signalée à la zone habitable optimiste. 0 = appartenance non signalée. Critère orbital du classement dans cet instantané.

**Unité** 0 / 1 · **Origine** Drapeau PHL · **Rôle** Leakage (lié à la cible)

Appartenance à la zone habitable optimiste : condition nécessaire de P_HABITABLE (70/70 habitables, NB02).

**Valeurs manquantes** brut 0.00 % · nettoyé —

### `P_HABZONE_CON` → Exclue

**Nom d’origine** `P_HABZONE_CON` · **Nom après nettoyage** Exclue

1 = appartenance signalée à la zone habitable conservatrice. Ce drapeau décrit l'orbite. La classe prudente P_HABITABLE décrit un échantillon de taille.

**Unité** 0 / 1 · **Origine** Drapeau PHL · **Rôle** Leakage (lié à la cible)

Appartenance à la zone habitable prudente : variable dérivée du même calcul que la cible.

**Valeurs manquantes** brut 0.00 % · nettoyé —

### `P_TYPE_TEMP` → Exclue

**Nom d’origine** `P_TYPE_TEMP` · **Nom après nettoyage** Exclue

Classe thermique relative aux zones du catalogue. Hot = côté chaud, Warm = zone tempérée, Cold = côté froid. Une absence peut refléter un calcul indisponible.

**Unité** — · **Origine** Classification PHL · **Rôle** Leakage (lié à la cible)

Classification thermique Hot/Warm/Cold : toutes les habitables sont 'Warm' (70/70, NB02).

**Valeurs manquantes** brut 4.18 % · nettoyé —

### `P_HABITABLE` → `habitabilite_classe`

**Nom d’origine** `P_HABITABLE` · **Nom après nettoyage** `habitabilite_classe`

0 = non retenue par le catalogue, 1 = candidate de l'échantillon prudent, 2 = candidate de l'échantillon optimiste. Le classement repose sur des critères de taille et d'orbite.

**Unité** 0 / 1 / 2 · **Origine** Cible PHL · **Rôle** cible

Classes sources 0, 1, 2 validées et conservées.

**Valeurs manquantes** brut 0.00 % · nettoyé 0.00 %

### `P_ESI` → Exclue

**Nom d’origine** `P_ESI` · **Nom après nettoyage** Exclue

Indice de similarité à la Terre fondé sur le flux et une grandeur de taille selon la version du HWC. La Terre vaut 1 par construction. L'indice ne mesure pas la présence de vie.

**Unité** indice 0–1 · **Origine** Calcul PHL · **Rôle** Leakage (lié à la cible)

Indice de ressemblance à la Terre. Il combine des informations de taille et de flux déjà présentes dans les entrées étudiées au notebook 02.

**Valeurs manquantes** brut 4.30 % · nettoyé —

### `S_CONSTELLATION` → Exclue

**Nom d’origine** `S_CONSTELLATION` · **Nom après nettoyage** Exclue

Nom de la constellation contenant la position de l'étoile.

**Unité** — · **Origine** Métadonnée · **Rôle** Identifiants & métadonnées

Constellation : métadonnée de position.

**Valeurs manquantes** brut 0.00 % · nettoyé —

### `S_CONSTELLATION_ABR` → Exclue

**Nom d’origine** `S_CONSTELLATION_ABR` · **Nom après nettoyage** Exclue

Abréviation de la constellation, par exemple Sco.

**Unité** — · **Origine** Métadonnée · **Rôle** Identifiants & métadonnées

Constellation (abréviation) : métadonnée de position.

**Valeurs manquantes** brut 0.00 % · nettoyé —

### `S_CONSTELLATION_ENG` → Exclue

**Nom d’origine** `S_CONSTELLATION_ENG` · **Nom après nettoyage** Exclue

Nom ou signification anglaise de la constellation, par exemple Scorpion.

**Unité** — · **Origine** Métadonnée · **Rôle** Identifiants & métadonnées

Constellation (nom anglais) : métadonnée de position.

**Valeurs manquantes** brut 0.00 % · nettoyé —

### `est_habitable`

**Nom d’origine** Créée par EVE · **Nom après nettoyage** `est_habitable`

1 si P_HABITABLE vaut 1 ou 2, 0 sinon. Utilisée pour la classification binaire.

**Unité** 0 / 1 · **Origine** Cible dérivée · **Rôle** Cible dérivée

Créée dans le notebook 03.

**Valeurs manquantes** brut — · nettoyé 0.00 %

### `habitabilite_libelle`

**Nom d’origine** Créée par EVE · **Nom après nettoyage** `habitabilite_libelle`

Libellé français de la classe HWC, réservé à l'affichage et aux graphiques.

**Unité** — · **Origine** Cible dérivée · **Rôle** Cible dérivée

Créée dans le notebook 03.

**Valeurs manquantes** brut — · nettoyé 0.00 %

### `densite_elevee`

**Nom d’origine** Créée par EVE · **Nom après nettoyage** `densite_elevee`

1 si P_DENSITY dépasse 3 ρ⊕, 0 si elle est renseignée et ne dépasse pas ce seuil. Un signal invite à examiner la provenance et les incertitudes.

**Unité** 0 / 1 · **Origine** Contrôle qualité EVE · **Rôle** Contrôle qualité EVE

Créée dans le notebook 03.

**Valeurs manquantes** brut — · nettoyé 0.00 %

### `fold`

**Nom d’origine** Créée par EVE · **Nom après nettoyage** `fold`

Pli de validation croisée attribué par étoile dans train.parquet. Le notebook 04 crée cette colonne.

**Unité** entier 0–4 · **Origine** Partition EVE · **Rôle** Partition EVE

Créée dans le notebook 04.

**Valeurs manquantes** brut — · nettoyé —
