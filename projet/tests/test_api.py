"""API : santé, clé, validation, codes d'erreur."""
import pytest
from conftest import CLE
from fastapi.testclient import TestClient

ENTETE = {"X-API-Key": CLE}


@pytest.fixture(scope="module")
def client(metriques):
    from monprojet.api.main import app

    with TestClient(app) as c:  # « with » lance le démarrage : le modèle est chargé
        yield c


def test_health_est_public_et_indique_les_dates(client):
    r = client.get("/health")
    assert r.status_code == 200
    corps = r.json()
    assert corps["modele_charge"] is True
    assert corps["premiere_date"] <= "2017-08-15" <= corps["derniere_date"]


def test_une_prevision_avec_la_cle(client):
    r = client.post("/v1/prevision", json={"date": "2017-08-15"}, headers=ENTETE)
    assert r.status_code == 200
    corps = r.json()
    assert len(corps["heures"]) == 24
    assert corps["periode"] == "test"
    assert set(corps["heures"][0]) == {"heure", "prevision_kwh", "baseline_kwh", "reel_kwh"}


@pytest.mark.parametrize("entete", [{}, {"X-API-Key": "mauvaise"}])
def test_sans_la_bonne_cle_401(client, entete):
    r = client.post("/v1/prevision", json={"date": "2017-08-15"}, headers=entete)
    assert r.status_code == 401


CAS_REFUSES = [
    ("date absente", "/v1/prevision", {}, 422),
    ("date impossible", "/v1/prevision", {"date": "2017-02-30"}, 422),
    ("texte au lieu d'une date", "/v1/prevision", {"date": "demain"}, 422),
    ("champ en trop", "/v1/prevision", {"date": "2017-08-15", "batiment": "autre"}, 422),
    ("date sans données", "/v1/prevision", {"date": "2030-01-01"}, 404),
    ("mauvaise route", "/v1/previsions", {"date": "2017-08-15"}, 404),
]


@pytest.mark.parametrize("description, url, corps, attendu", CAS_REFUSES)
def test_requete_refusee(client, description, url, corps, attendu):
    assert client.post(url, json=corps, headers=ENTETE).status_code == attendu


def test_sans_modele_503(client):
    from monprojet.api import main

    sauvegarde = main.etat["previsionniste"]
    main.etat["previsionniste"] = None
    try:
        r = client.post("/v1/prevision", json={"date": "2017-08-15"}, headers=ENTETE)
        assert r.status_code == 503
        assert client.get("/health").json()["modele_charge"] is False
    finally:
        main.etat["previsionniste"] = sauvegarde
