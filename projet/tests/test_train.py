"""Entraînement : métriques, baseline, critère d'acceptation, sauvegarde."""
import json

from monprojet import config
from monprojet.train import evaluer


def test_les_metriques_sont_justes_sur_un_exemple_calcule_a_la_main():
    m = evaluer([100, 200], [110, 180])
    # erreurs 10 et 20 : MAE 15, RMSE racine((100 + 400) / 2) = 15,81, MAPE (10 % + 10 %) / 2 = 10 %
    assert m == {"mae": 15.0, "rmse": 15.81, "mape": 10.0}


def test_le_modele_bat_la_baseline_et_il_est_sauvegarde(metriques):
    assert metriques["modele"] in {"regression_lineaire", "gradient_boosting"}
    assert metriques["test"]["modele"]["mae"] < metriques["test"]["baseline"]["mae"]
    assert metriques["accepte"] is True
    assert config.FICHIER_MODELE.exists()
    sur_disque = json.loads(config.FICHIER_METRIQUES.read_text(encoding="utf-8"))
    assert sur_disque["gain_mae"] == metriques["gain_mae"] >= config.SEUIL_GAIN_MAE


def test_le_meilleur_modele_est_choisi_sur_la_validation_pas_sur_le_test(metriques):
    v = metriques["validation"]
    candidats = {k: v[k]["mae"] for k in ("regression_lineaire", "gradient_boosting")}
    assert metriques["modele"] == min(candidats, key=candidats.get)
