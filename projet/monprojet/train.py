"""Entraînement, évaluation et sauvegarde du modèle.

Utilisation :
    python -m monprojet.train
"""

import json

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from monprojet import config
from monprojet.data import CIBLE, FEATURES, X_y, decouper, preparer

CATEGORIELLES = ["heure", "jour_semaine", "mois"]


# --------------------------------------------------------------------------
# Métriques
# --------------------------------------------------------------------------
def evaluer(y_vrai, y_pred) -> dict:
    y_vrai, y_pred = np.asarray(y_vrai), np.asarray(y_pred)
    return {
        "mae": round(float(mean_absolute_error(y_vrai, y_pred)), 2),
        "rmse": round(float(np.sqrt(mean_squared_error(y_vrai, y_pred))), 2),
        "mape": round(float(np.mean(np.abs((y_vrai - y_pred) / y_vrai)) * 100), 2),
    }


# --------------------------------------------------------------------------
# Modèles candidats
# --------------------------------------------------------------------------
def baseline(df: pd.DataFrame) -> pd.Series:
    """Baseline naïve : même heure, 7 jours avant."""
    return df["lag_168"]


def candidats() -> dict:
    numeriques = [f for f in FEATURES if f not in CATEGORIELLES]
    lineaire = make_pipeline(
        ColumnTransformer(
            [
                ("cat", OneHotEncoder(handle_unknown="ignore"), CATEGORIELLES),
                ("num", StandardScaler(), numeriques),
            ]
        ),
        LinearRegression(),
    )
    arbres = HistGradientBoostingRegressor(
        max_iter=400, learning_rate=0.05, random_state=config.GRAINE
    )
    return {"regression_lineaire": lineaire, "gradient_boosting": arbres}


# --------------------------------------------------------------------------
# Pipeline complet
# --------------------------------------------------------------------------
def entrainer() -> dict:
    df = preparer()
    train, val, test = decouper(df)
    X_train, y_train = X_y(train)
    X_val, y_val = X_y(val)

    # 1. Choix du modèle sur la validation
    resultats = {"baseline": evaluer(y_val, baseline(val))}
    for nom, modele in candidats().items():
        modele.fit(X_train, y_train)
        resultats[nom] = evaluer(y_val, modele.predict(X_val))
        print(f"[validation] {nom:20s} {resultats[nom]}")
    print(f"[validation] {'baseline':20s} {resultats['baseline']}")

    meilleur = min(candidats(), key=lambda n: resultats[n]["mae"])
    print(f"Meilleur modèle : {meilleur}")

    # 2. Réentraînement sur train + validation, puis test final
    train_val = pd.concat([train, val])
    modele = candidats()[meilleur].fit(*X_y(train_val))
    X_test, y_test = X_y(test)
    score_test = evaluer(y_test, modele.predict(X_test))
    score_baseline = evaluer(y_test, baseline(test))
    gain = 1 - score_test["mae"] / score_baseline["mae"]
    accepte = gain >= config.SEUIL_GAIN_MAE

    print(f"[test] {meilleur} {score_test}")
    print(f"[test] baseline {score_baseline}")
    print(f"Gain MAE vs baseline : {gain:.1%} -> {'ACCEPTÉ' if accepte else 'REFUSÉ'}"
          f" (seuil {config.SEUIL_GAIN_MAE:.0%})")

    # 3. Sauvegarde
    metriques = {
        "batiment": config.BATIMENT,
        "modele": meilleur,
        "validation": resultats,
        "test": {"modele": score_test, "baseline": score_baseline},
        "gain_mae": round(gain, 4),
        "accepte": accepte,
    }
    config.DOSSIER_MODELS.mkdir(parents=True, exist_ok=True)
    if accepte:
        joblib.dump({"modele": modele, "features": FEATURES, "cible": CIBLE},
                    config.FICHIER_MODELE)
        print(f"Modèle sauvegardé : {config.FICHIER_MODELE}")
    config.FICHIER_METRIQUES.write_text(
        json.dumps(metriques, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return metriques


if __name__ == "__main__":
    entrainer()
