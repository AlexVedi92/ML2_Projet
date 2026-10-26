# Tutoriel uv
## Installation
### Windows
Dans *Powershell* :
```powershell
-ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```
**Ou** dans le *cmd* :
```bash
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

### Mac
Si vous avez *curl* :
```shell
curl -LsSf https://astral.sh/uv/install.sh | sh
```
si vous n'avez pas *curl*, utilisez *wget* :
```shell
wget -qO- https://astral.sh/uv/install.sh | sh
```

## Commandes
Pour installer python (bien que ça se fasse automatiquement à la synchronisation) :
```bash
uv python install 3.XX
```
Pour créer/synchroniser l'environnement à partir d'un fichier pyproject.toml et uv.lock :
```bash
uv sync
```
Pour rentrer dans l'environnement :
```bash
.venv\Scripts\activate
```
Ajouter un module :
```bash
uv add module
```
Exécuter un fichier :
```bash
uv run file.py
```

## Documentation
[Lien vers la documentation](https://docs.astral.sh/uv/getting-started/features)