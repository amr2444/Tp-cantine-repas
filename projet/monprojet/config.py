"""Chemins et paramètres du projet.

Tout ce qui peut changer (bâtiment, dates de découpage, chemins) est ici,
pour ne jamais l'écrire « en dur » dans le reste du code.
"""

import os
from pathlib import Path

# --- Chemins ---------------------------------------------------------------
RACINE = Path(__file__).resolve().parent.parent
DOSSIER_DATA = Path(os.getenv("DOSSIER_DATA", RACINE / "data"))
DOSSIER_MODELS = Path(os.getenv("DOSSIER_MODELS", RACINE / "models"))

FICHIER_DONNEES = DOSSIER_DATA / "batiment.csv"
FICHIER_MODELE = DOSSIER_MODELS / "modele.joblib"
FICHIER_METRIQUES = DOSSIER_MODELS / "metriques.json"

# --- Source des données : Building Data Genome Project 2 -------------------
BATIMENT = os.getenv("BATIMENT", "Hog_office_Betsy")
SITE = BATIMENT.split("_")[0]  # le site est le début du nom : "Hog"

_BASE_URL = (
    "https://media.githubusercontent.com/media/"
    "buds-lab/building-data-genome-project-2/master/data"
)
URL_ELECTRICITE = f"{_BASE_URL}/meters/cleaned/electricity_cleaned.csv"
URL_METEO = f"{_BASE_URL}/weather/weather.csv"

# --- Découpage temporel (jamais aléatoire) ---------------------------------
# entraînement : 2016            -> le modèle apprend
# validation   : 1er semestre 2017 -> on choisit le meilleur modèle
# test         : 2e semestre 2017  -> on mesure la performance finale
DEBUT_VALIDATION = "2017-01-01"
DEBUT_TEST = "2017-07-01"

# --- Prévision --------------------------------------------------------------
HORIZON = 24  # on prévoit les 24 prochaines heures
LAGS = [24, 48, 168]  # consommation il y a 1 jour, 2 jours, 1 semaine
TROU_MAX_INTERPOLATION = 6  # on bouche les trous de 6 h maximum

# --- Critère d'acceptation (voir docs/adr/001-seuil.md) --------------------
SEUIL_GAIN_MAE = 0.10  # le modèle doit battre la baseline d'au moins 10 %

GRAINE = 42


# --- API (lus à chaque appel : les tests peuvent les changer) ----------------
def cle_api() -> str | None:
    """La clé que les clients doivent présenter (fichier .env, jamais dans Git)."""
    return os.getenv("API_KEY") or None


def origines_cors() -> list[str]:
    """Les pages web autorisées à appeler l'API depuis un navigateur."""
    brut = os.getenv("CORS_ORIGINS", "http://localhost:8501,http://127.0.0.1:8501")
    return [o.strip() for o in brut.split(",") if o.strip()]
