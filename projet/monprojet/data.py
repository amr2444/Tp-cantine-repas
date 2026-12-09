"""Chargement, nettoyage, création des variables et découpage temporel.

Utilisation :
    python -m monprojet.data      # télécharge et prépare data/batiment.csv
"""

import http.client
import shutil
import urllib.request
from pathlib import Path

import pandas as pd
from pandas.tseries.holiday import USFederalHolidayCalendar

from monprojet import config

CIBLE = "consommation_kwh"

FEATURES = [
    "temperature",
    "heure",
    "jour_semaine",
    "mois",
    "week_end",
    "ferie",
    *[f"lag_{d}" for d in config.LAGS],
    "moyenne_24h",
    "moyenne_7j",
]


# --------------------------------------------------------------------------
# 1. Téléchargement (une seule fois)
# --------------------------------------------------------------------------
def _telecharger_fichier(url: str, destination: Path, essais: int = 3) -> Path:
    """Télécharge un fichier par morceaux (reprend en cas de coupure).
    Ne fait rien si le fichier existe déjà."""
    if destination.exists():
        print(f"Déjà présent : {destination.name}")
        return destination
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporaire = destination.with_suffix(".part")

    for essai in range(1, essais + 1):
        deja = temporaire.stat().st_size if temporaire.exists() else 0
        requete = urllib.request.Request(url, headers={"Range": f"bytes={deja}-"})
        try:
            with urllib.request.urlopen(requete, timeout=60) as reponse, \
                    open(temporaire, "ab" if deja else "wb") as f:
                if deja and reponse.status != 206:  # le serveur ignore la reprise
                    f.seek(0)
                    f.truncate()
                shutil.copyfileobj(reponse, f, length=1024 * 1024)
            temporaire.rename(destination)
            print(f"Téléchargé : {destination.name}")
            return destination
        except (OSError, http.client.HTTPException) as erreur:
            print(f"Coupure ({erreur}), nouvel essai {essai}/{essais}...")
    raise RuntimeError(f"Échec du téléchargement de {url}")


def telecharger(batiment: str = config.BATIMENT) -> pd.DataFrame:
    """Récupère la consommation du bâtiment et la météo de son site,
    puis les enregistre dans data/batiment.csv.

    Le fichier source contient ~1 500 bâtiments (175 Mo) : on le télécharge
    une fois dans data/brut/, puis on ne garde que la colonne de notre bâtiment.
    """
    site = batiment.split("_")[0]
    brut = config.DOSSIER_DATA / "brut"
    print("Téléchargement des données brutes (≈195 Mo au total, patience)...")
    f_elec = _telecharger_fichier(config.URL_ELECTRICITE, brut / "electricity_cleaned.csv")
    f_meteo = _telecharger_fichier(config.URL_METEO, brut / "weather.csv")

    conso = pd.read_csv(
        f_elec,
        usecols=["timestamp", batiment],
        parse_dates=["timestamp"],
    ).rename(columns={batiment: CIBLE})

    meteo = pd.read_csv(
        f_meteo,
        usecols=["timestamp", "site_id", "airTemperature"],
        parse_dates=["timestamp"],
    )
    meteo = (
        meteo[meteo["site_id"] == site]
        .drop(columns="site_id")
        .rename(columns={"airTemperature": "temperature"})
    )

    df = conso.merge(meteo, on="timestamp", how="left")
    config.DOSSIER_DATA.mkdir(parents=True, exist_ok=True)
    df.to_csv(config.FICHIER_DONNEES, index=False)
    print(f"Enregistré : {config.FICHIER_DONNEES} ({len(df)} lignes)")
    return df


# --------------------------------------------------------------------------
# 2. Chargement et nettoyage
# --------------------------------------------------------------------------
def charger(chemin=config.FICHIER_DONNEES) -> pd.DataFrame:
    """Lit data/batiment.csv et renvoie une série horaire propre,
    indexée par la date-heure."""
    df = pd.read_csv(chemin, parse_dates=["timestamp"]).set_index("timestamp")
    return nettoyer(df)


def nettoyer(df: pd.DataFrame) -> pd.DataFrame:
    """- force un pas horaire régulier (les heures manquantes deviennent NaN)
    - bouche les petits trous (≤ 6 h) par interpolation
    - supprime les consommations négatives (impossibles)
    """
    df = df.sort_index()
    df = df[~df.index.duplicated(keep="first")]
    df = df.asfreq("h")

    df.loc[df[CIBLE] < 0, CIBLE] = float("nan")
    lim = config.TROU_MAX_INTERPOLATION
    df[CIBLE] = _boucher_petits_trous(df[CIBLE], lim)
    df["temperature"] = _boucher_petits_trous(df["temperature"], lim)
    return df


def _boucher_petits_trous(serie: pd.Series, taille_max: int) -> pd.Series:
    """Interpole uniquement les trous de `taille_max` heures au plus.

    Attention : interpolate(limit=6) ne suffit pas, il remplit les 6 premières
    heures de n'importe quel trou, même d'une semaine. Ici, un long trou reste
    entièrement vide (ces heures seront ensuite écartées par preparer()).
    """
    manquant = serie.isna()
    numero_trou = (~manquant).cumsum()                       # même numéro pour toutes les heures d'un trou
    taille_trou = manquant.groupby(numero_trou).transform("sum")
    remplie = serie.interpolate(limit_area="inside")
    return remplie.where(~manquant | (taille_trou <= taille_max))


# --------------------------------------------------------------------------
# 3. Variables explicatives (features)
# --------------------------------------------------------------------------
def ajouter_features(df: pd.DataFrame) -> pd.DataFrame:
    """Ajoute les variables calendrier et historiques.

    Attention à la fuite temporelle : on prévoit jusqu'à 24 h à l'avance,
    donc on n'utilise que des valeurs vieilles d'au moins 24 h
    (lags ≥ 24, moyennes glissantes décalées de 24 h).
    """
    df = df.copy()
    idx = df.index

    df["heure"] = idx.hour
    df["jour_semaine"] = idx.dayofweek  # 0 = lundi
    df["mois"] = idx.month
    df["week_end"] = (idx.dayofweek >= 5).astype(int)

    # le bâtiment est aux États-Unis : jours fériés fédéraux américains
    jours_feries = USFederalHolidayCalendar().holidays(idx.min(), idx.max())
    df["ferie"] = idx.normalize().isin(jours_feries).astype(int)

    for d in config.LAGS:
        df[f"lag_{d}"] = df[CIBLE].shift(d)

    passe = df[CIBLE].shift(config.HORIZON)
    df["moyenne_24h"] = passe.rolling(24).mean()
    df["moyenne_7j"] = passe.rolling(168).mean()
    return df


def preparer(chemin=config.FICHIER_DONNEES) -> pd.DataFrame:
    """Chargement + nettoyage + features, sans les lignes incomplètes."""
    df = ajouter_features(charger(chemin))
    return df.dropna(subset=FEATURES + [CIBLE])


# --------------------------------------------------------------------------
# 4. Découpage temporel
# --------------------------------------------------------------------------
def decouper(df: pd.DataFrame):
    """Découpe dans l'ordre du temps : entraînement / validation / test.
    Jamais de mélange aléatoire (voir docs/adr/002-validation.md)."""
    train = df[df.index < config.DEBUT_VALIDATION]
    val = df[(df.index >= config.DEBUT_VALIDATION) & (df.index < config.DEBUT_TEST)]
    test = df[df.index >= config.DEBUT_TEST]
    return train, val, test


def X_y(df: pd.DataFrame):
    return df[FEATURES], df[CIBLE]


if __name__ == "__main__":
    telecharger()
    train, val, test = decouper(preparer())
    print(f"train : {len(train)} h | validation : {len(val)} h | test : {len(test)} h")
