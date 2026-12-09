"""Préparation commune des tests : un faux bâtiment, sans téléchargement.

Les tests ne téléchargent jamais les vraies données (195 Mo) : ils fabriquent
deux ans de relevés horaires synthétiques, avec les mêmes colonnes que
data/batiment.csv, dans un dossier temporaire.
"""
import os
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

# Les chemins sont lus par monprojet.config à l'import : on les fixe AVANT d'importer monprojet
_DOSSIER = Path(tempfile.mkdtemp(prefix="pce-tests-"))
os.environ["DOSSIER_DATA"] = str(_DOSSIER / "data")
os.environ["DOSSIER_MODELS"] = str(_DOSSIER / "models")
os.environ["API_KEY"] = "cle-de-test"

CLE = "cle-de-test"


def faux_batiment(debut="2016-01-01", fin="2017-12-31 23:00", graine=0) -> pd.DataFrame:
    """Un bureau : occupé en semaine de 7 h à 19 h, chauffage et climatisation selon la température."""
    idx = pd.date_range(debut, fin, freq="h")
    rng = np.random.default_rng(graine)
    heure, jour = idx.hour, idx.dayofweek
    temperature = (15 + 12 * np.sin((idx.dayofyear - 110) / 365 * 2 * np.pi)
                   + 5 * np.sin((heure - 9) / 24 * 2 * np.pi) + rng.normal(0, 2, len(idx)))
    occupe = ((heure >= 7) & (heure <= 19) & (jour < 5)).astype(float)
    conso = 80 + 120 * occupe + 2.5 * np.abs(temperature - 18) + rng.normal(0, 8, len(idx))
    return pd.DataFrame({
        "timestamp": idx,
        "consommation_kwh": conso.round(2),
        "temperature": temperature.round(1),
    })


@pytest.fixture(scope="session")
def fichier_donnees() -> Path:
    from monprojet import config

    config.DOSSIER_DATA.mkdir(parents=True, exist_ok=True)
    faux_batiment().to_csv(config.FICHIER_DONNEES, index=False)
    return config.FICHIER_DONNEES


@pytest.fixture(scope="session")
def metriques(fichier_donnees) -> dict:
    """Entraîne une fois pour toute la session (quelques secondes)."""
    from monprojet.train import entrainer

    return entrainer()
