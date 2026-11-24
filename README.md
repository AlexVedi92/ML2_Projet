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

## Dictionnaire de données
Les [données](https://phl.upr.edu/hwc/data?utm_source) concernent des exo-planètes. L'objectif sera d'identifiée si elles sont habitables.

|**Colonne**|**Description**|**Type**|
|:--|:--|:--|
|Name|Nom de l'exoplanète|str|
|Type|Type de planète|categorical|
|Detection Method|Méthode de détection|categorical|
|Mass|Masse de la planète en |numerical|
|Radius||numerical|
|Flux||numerical|
|Tsurf||numerical|
|Period|Période de révolution en jour|numerical|
|Distance|Distance de la Terre en année lumière|numerical|
|Age|Age en millions d'années|numerical|
|ESI|Score de similarité à la Terre|numerical|