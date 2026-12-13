"""API FastAPI du projet EVE (Exoplanet Vitality Evaluator)."""

from typing import Any

__all__ = ["app", "create_app"]


def __getattr__(name: str) -> Any:
    # Import paresseux : `api.main` construit l'application à l'import. Le charger ici
    # d'office ferait boucler `training` (qui importe api.config) avec api.main.
    if name in __all__:
        from . import main

        return getattr(main, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
