"""Chargement du modèle et prévision des 24 heures d'une journée.

Utilisation :
    python -m monprojet.predict 2017-08-15

Le modèle prévoit la consommation heure par heure d'un jour J. Toutes les
variables historiques (lags, moyennes glissantes) ont au moins 24 h : elles
sont connues la veille au soir. La température du jour J est lue dans les
données ; en production, ce serait la température *prévue* par la météo
(voir docs/etude-de-conception.md, section 7).
"""

import json
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import joblib
import pandas as pd

from monprojet import config
from monprojet.data import CIBLE, ajouter_features, charger


class DateHorsDonnees(ValueError):
    """La date demandée n'a pas assez d'historique, ou pas de données."""


@dataclass
class Previsionniste:
    modele: object
    features: list[str]
    historique: pd.DataFrame  # données nettoyées + features, indexées par l'heure
    nom_modele: str = "inconnu"

    @classmethod
    def charger(
        cls,
        fichier_modele: Path = config.FICHIER_MODELE,
        fichier_donnees: Path = config.FICHIER_DONNEES,
        fichier_metriques: Path = config.FICHIER_METRIQUES,
    ) -> "Previsionniste":
        """Charge le modèle sauvegardé par train.py et l'historique du bâtiment.
        Lève FileNotFoundError si l'un des deux manque."""
        if not Path(fichier_modele).exists():
            raise FileNotFoundError(f"Modèle introuvable : {fichier_modele}")
        paquet = joblib.load(fichier_modele)
        historique = ajouter_features(charger(fichier_donnees))
        nom = "inconnu"
        if Path(fichier_metriques).exists():
            nom = json.loads(Path(fichier_metriques).read_text(encoding="utf-8")).get("modele", nom)
        return cls(paquet["modele"], paquet["features"], historique, nom)

    # ------------------------------------------------------------------
    def dates_disponibles(self) -> tuple[date, date]:
        """Première et dernière date que l'on peut prévoir."""
        complet = self.historique.dropna(subset=self.features)
        return complet.index.min().date(), complet.index.max().date()

    def prevoir(self, jour: date) -> dict:
        """Prévision heure par heure du jour demandé, avec la consommation
        réelle et la baseline (même heure, 7 jours avant) pour comparaison."""
        debut = pd.Timestamp(jour)
        heures = self.historique.loc[debut: debut + pd.Timedelta(hours=23)]
        if len(heures) < 24 or heures[self.features].isna().any().any():
            premier, dernier = self.dates_disponibles()
            raise DateHorsDonnees(
                f"Pas de prévision possible pour le {jour} : choisissez une date "
                f"entre le {premier} et le {dernier}, sans trou dans les données."
            )

        prevision = self.modele.predict(heures[self.features])
        lignes = []
        for (moment, ligne), prevu in zip(heures.iterrows(), prevision, strict=True):
            reel = ligne[CIBLE]
            lignes.append({
                "heure": moment.strftime("%Y-%m-%dT%H:%M"),
                "prevision_kwh": round(float(prevu), 2),
                "baseline_kwh": round(float(ligne["lag_168"]), 2),
                "reel_kwh": None if pd.isna(reel) else round(float(reel), 2),
            })

        # Le modèle final est entraîné sur 2016 + 1er semestre 2017 : seules les dates
        # de la période de test donnent une idée honnête de sa qualité.
        periode = "test" if debut >= pd.Timestamp(config.DEBUT_TEST) else "entrainement"

        total_prevu = sum(lg["prevision_kwh"] for lg in lignes)
        pic = max(lignes, key=lambda lg: lg["prevision_kwh"])
        return {
            "batiment": config.BATIMENT,
            "date": jour.isoformat(),
            "modele": self.nom_modele,
            "periode": periode,
            "total_prevu_kwh": round(total_prevu, 1),
            "pic": {"heure": pic["heure"], "prevision_kwh": pic["prevision_kwh"]},
            "heures": lignes,
        }


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print("Usage : python -m monprojet.predict AAAA-MM-JJ")
        return 2
    try:
        prev = Previsionniste.charger()
        resultat = prev.prevoir(date.fromisoformat(argv[0]))
    except (FileNotFoundError, DateHorsDonnees, ValueError) as erreur:
        print(erreur)
        return 1
    print(f"{resultat['batiment']} · {resultat['date']} · modèle : {resultat['modele']}")
    print(f"{'heure':>6} {'prévu':>9} {'réel':>9} {'baseline':>9}")
    for lg in resultat["heures"]:
        reel = "-" if lg["reel_kwh"] is None else f"{lg['reel_kwh']:.1f}"
        print(f"{lg['heure'][-5:]:>6} {lg['prevision_kwh']:9.1f} {reel:>9} {lg['baseline_kwh']:9.1f}")
    print(f"Total prévu : {resultat['total_prevu_kwh']} kWh · pic à {resultat['pic']['heure'][-5:]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
