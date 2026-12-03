# Dictionnaire de données

Les [données](https://phl.upr.edu/hwc/data) concernent des exoplanètes issues du *Habitable Worlds Catalog* (PHL). L'objectif est d'identifier si elles sont potentiellement habitables.

Ce dictionnaire regroupe les **28 colonnes conservées ou créées** dans le jeu nettoyé (`hwc_nettoye.parquet`), ainsi que la colonne `fold` ajoutée dans `train.parquet` pour la validation croisée. Pour le détail complet des transformations et des 93 colonnes écartées, voir [dictionnaire_colonnes.md](dictionnaire_colonnes.md) et [colonnes_exclues.md](colonnes_exclues.md).

| **Colonne** | **Nom original** | **Description** | **Type** |
| :--- | :--- | :--- | :--- |
| `planete_nom` | `P_NAME` | Identifiant unique de l'exoplanète | `str` |
| `etoile_nom` | `S_NAME` | Nom de l'étoile hôte (clé de groupe pour le découpage train/test et les plis) | `str` |
| `habitabilite_classe` | `P_HABITABLE` | Classe d'habitabilité HWC (`0` = non retenue, `1` = candidate prudente, `2` = candidate optimiste) — cible multiclasse | `categorical` |
| `est_habitable` | Créée par EVE | Indicateur d'habitabilité (`1` si `habitabilite_classe` vaut 1 ou 2, `0` sinon) — cible binaire | `binary` |
| `habitabilite_libelle` | Créée par EVE | Libellé français de la classe HWC (réservé à l'affichage et aux graphiques) | `str` |
| `planete_rayon_terre` | `P_RADIUS` | Rayon de la planète en rayons terrestres (R⊕) | `numerical` |
| `planete_masse_terre` | `P_MASS` | Masse de la planète (mesurée, minimale ou estimée) en masses terrestres (M⊕) | `numerical` |
| `planete_densite_terre` | `P_DENSITY` | Densité moyenne de la planète en densités terrestres (1 ρ⊕ ≈ 5,5 g/cm³) | `numerical` |
| `planete_gravite_terre` | `P_GRAVITY` | Accélération de gravité de surface en unités terrestres (g⊕) | `numerical` |
| `planete_vitesse_liberation_terre` | `P_ESCAPE` | Vitesse de libération de surface relative à la Terre (v_esc,⊕) | `numerical` |
| `planete_periode_jours` | `P_PERIOD` | Période de révolution orbitale autour de l'étoile en jours | `numerical` |
| `planete_demi_grand_axe_ua` | `P_SEMI_MAJOR_AXIS` | Demi-grand axe de l'orbite en unités astronomiques (UA) | `numerical` |
| `planete_excentricite` | `P_ECCENTRICITY` | Excentricité orbitale (`0` pour un cercle, dans `[0; 1[` pour une ellipse, sans unité) | `numerical` |
| `planete_flux_recu_terre` | `P_FLUX` | Flux stellaire incident moyen reçu par la planète en flux terrestres (1 S⊕ ≈ 1 361 W/m²) | `numerical` |
| `planete_temp_equilibre_k` | `P_TEMP_EQUIL` | Température d'équilibre radiatif modélisée (albédo 0,3, sans effet de serre) en kelvins (K) | `numerical` |
| `etoile_masse_soleil` | `S_MASS` | Masse de l'étoile hôte en masses solaires (M☉) | `numerical` |
| `etoile_rayon_soleil` | `S_RADIUS` | Rayon de l'étoile hôte en rayons solaires (R☉) | `numerical` |
| `etoile_temperature_k` | `S_TEMPERATURE` | Température effective photosphérique de l'étoile en kelvins (K) | `numerical` |
| `etoile_luminosite_soleil` | `S_LUMINOSITY` | Luminosité bolométrique de l'étoile relative au Soleil (L☉) | `numerical` |
| `etoile_metallicite_dex` | `S_METALLICITY` | Métallicité stellaire sur une échelle logarithmique relative au Soleil (dex) | `numerical` |
| `etoile_age_gyr` | `S_AGE` | Âge estimé de l'étoile en milliards d'années (Gyr) | `numerical` |
| `etoile_type_spectral` | `S_TYPE_TEMP` | Type spectral simplifié de l'étoile (`M`, `K`, `G`, `F`, etc.) | `categorical` |
| `methode_detection` | `P_DETECTION` | Méthode de découverte de l'exoplanète (*Transit*, *Radial Velocity*, etc.) | `categorical` |
| `masse_origine` | `P_MASS_ORIGIN` | Provenance de la masse planétaire (`mesuree`, `estimee_depuis_rayon`, `minimale_msini`, `msini_corrigee_inclinaison`) | `categorical` |
| `masse_est_une_borne` | `P_MASS_LIMIT` | Indique si la masse est une borne (`1` = borne signalée, `0` = aucune borne) | `binary` |
| `excentricite_est_une_borne` | `P_ECCENTRICITY_LIMIT` | Indique si l'excentricité est une borne (`1` = borne signalée, `0` = aucune borne) | `binary` |
| `age_est_une_borne` | `S_AGE_LIMIT` | Indique si l'âge stellaire est une borne (`1` = borne signalée, `0` = aucune borne) | `binary` |
| `densite_elevee` | Créée par EVE | Contrôle qualité signalant une densité supérieure à 3 ρ⊕ (`1` = oui, `0` = non) | `binary` |
| `fold` | Créée par EVE | Pli de validation croisée attribué par étoile dans `train.parquet` (entier de `0` à `4`) | `int` |
