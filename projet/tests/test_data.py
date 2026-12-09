"""Données : nettoyage, variables, et surtout pas de fuite du futur."""
import numpy as np
import pandas as pd

from monprojet import config
from monprojet.data import CIBLE, FEATURES, ajouter_features, decouper, nettoyer, preparer


def _serie(n=400, debut="2016-03-01"):
    idx = pd.date_range(debut, periods=n, freq="h")
    return pd.DataFrame({CIBLE: np.arange(n, dtype=float), "temperature": 10.0}, index=idx)


def test_les_heures_manquantes_sont_recreees_et_les_petits_trous_bouches():
    df = _serie().drop(pd.Timestamp("2016-03-02 05:00"))
    propre = nettoyer(df)
    assert len(propre) == 400                                       # pas horaire régulier
    assert propre.loc["2016-03-02 05:00", CIBLE] == 29.0            # interpolé entre 28 et 30


def test_les_longs_trous_ne_sont_pas_inventes():
    df = _serie()
    df.loc["2016-03-03 00:00":"2016-03-03 11:00", CIBLE] = np.nan   # 12 h > TROU_MAX_INTERPOLATION
    assert nettoyer(df).loc["2016-03-03 00:00":"2016-03-03 11:00", CIBLE].isna().all()


def test_une_consommation_negative_est_rejetee():
    df = _serie()
    df.iloc[100:110, 0] = -5.0  # 10 h impossibles : trop long pour interpoler
    assert nettoyer(df).iloc[100:110][CIBLE].isna().all()


def test_les_variables_ne_regardent_jamais_moins_de_24_h_en_arriere():
    df = ajouter_features(_serie())
    t = pd.Timestamp("2016-03-10 12:00")
    assert df.loc[t, "lag_24"] == df.loc[t - pd.Timedelta(hours=24), CIBLE]
    assert df.loc[t, "lag_168"] == df.loc[t - pd.Timedelta(hours=168), CIBLE]
    # la moyenne sur 24 h s'arrête 24 h avant l'heure prévue
    fenetre = df.loc[t - pd.Timedelta(hours=47): t - pd.Timedelta(hours=24), CIBLE]
    assert df.loc[t, "moyenne_24h"] == fenetre.mean()


def test_calendrier_week_end_et_jour_ferie():
    df = ajouter_features(_serie(n=24 * 10, debut="2016-07-01"))
    assert df.loc["2016-07-02 10:00", "week_end"] == 1              # samedi
    assert df.loc["2016-07-04 10:00", "ferie"] == 1                 # Independence Day
    assert df.loc["2016-07-05 10:00", "ferie"] == 0


def test_le_decoupage_respecte_l_ordre_du_temps(fichier_donnees):
    train, val, test = decouper(preparer(fichier_donnees))
    assert train.index.max() < pd.Timestamp(config.DEBUT_VALIDATION) <= val.index.min()
    assert val.index.max() < pd.Timestamp(config.DEBUT_TEST) <= test.index.min()
    assert len(train) and len(val) and len(test)
    assert not train[FEATURES].isna().any().any()
