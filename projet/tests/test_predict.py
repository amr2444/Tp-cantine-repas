"""Prévision : 24 heures, comparaisons, dates refusées."""
from datetime import date

import pytest

from monprojet.predict import DateHorsDonnees, Previsionniste


@pytest.fixture(scope="module")
def prev(metriques):
    return Previsionniste.charger()


def test_une_journee_donne_24_heures(prev):
    res = prev.prevoir(date(2017, 8, 15))
    assert len(res["heures"]) == 24
    assert res["heures"][0]["heure"] == "2017-08-15T00:00"
    assert res["periode"] == "test"
    assert all(h["prevision_kwh"] > 0 and h["reel_kwh"] is not None for h in res["heures"])
    assert res["total_prevu_kwh"] == pytest.approx(sum(h["prevision_kwh"] for h in res["heures"]), abs=0.5)


def test_une_date_d_entrainement_est_signalee(prev):
    assert prev.prevoir(date(2016, 5, 10))["periode"] == "entrainement"


@pytest.mark.parametrize("jour", [date(2015, 6, 1), date(2016, 1, 2), date(2030, 1, 1)])
def test_une_date_sans_historique_est_refusee(prev, jour):
    with pytest.raises(DateHorsDonnees):
        prev.prevoir(jour)


def test_sans_modele_le_chargement_echoue_clairement(tmp_path):
    with pytest.raises(FileNotFoundError):
        Previsionniste.charger(fichier_modele=tmp_path / "absent.joblib")
