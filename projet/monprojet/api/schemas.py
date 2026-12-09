"""Schémas d'entrée et de sortie de l'API, validés par Pydantic."""
import datetime as dt  # « dt.date » : un champ s'appelle date, le type ne doit pas porter le même nom

from pydantic import BaseModel, ConfigDict, Field


class DemandePrevision(BaseModel):
    """Le jour dont on veut la courbe de consommation heure par heure."""

    model_config = ConfigDict(
        extra="forbid",  # un champ inconnu est refusé (422), pas ignoré en silence
        json_schema_extra={"examples": [{"date": "2017-08-15"}]},
    )

    date: dt.date = Field(description="Jour à prévoir (AAAA-MM-JJ)")


class HeurePrevue(BaseModel):
    heure: str = Field(description="Début de l'heure, AAAA-MM-JJTHH:MM")
    prevision_kwh: float = Field(description="Consommation prévue (kWh)")
    baseline_kwh: float = Field(description="Même heure, 7 jours avant (kWh)")
    reel_kwh: float | None = Field(description="Consommation mesurée, si connue (kWh)")


class Pic(BaseModel):
    heure: str
    prevision_kwh: float


class PrevisionOut(BaseModel):
    batiment: str
    date: dt.date
    modele: str
    periode: str = Field(description="« test » si la date n'a pas servi à l'entraînement")
    total_prevu_kwh: float
    pic: Pic
    heures: list[HeurePrevue]


class HealthOut(BaseModel):
    status: str
    modele_charge: bool
    premiere_date: dt.date | None = None
    derniere_date: dt.date | None = None
