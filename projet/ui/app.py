"""Interface Streamlit : la courbe de consommation prévue pour un jour choisi.

Lancement : python -m streamlit run ui/app.py
(l'API doit tourner : uvicorn monprojet.api.main:app --env-file .env)
"""
import os
from datetime import date

import httpx
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Prévision de consommation", page_icon="⚡", layout="wide")
st.title("Prévision de la consommation électrique")

with st.sidebar:
    url = st.text_input("URL de l'API", os.getenv("API_URL", "http://localhost:8000"))
    cle = st.text_input("Clé API", type="password")
    st.caption("La clé est celle du fichier .env de l'API.")


@st.cache_data(ttl=60)
def sante(url: str) -> dict | None:
    try:
        return httpx.get(f"{url}/health", timeout=5).json()
    except httpx.HTTPError:
        return None


etat = sante(url)
if etat is None:
    st.error("API injoignable : l'API est-elle lancée, et l'URL est-elle juste ?")
    st.stop()
if not etat["modele_charge"]:
    st.warning("L'API tourne, mais aucun modèle n'est chargé : lancez `python -m monprojet.train`.")
    st.stop()

premiere = date.fromisoformat(etat["premiere_date"])
derniere = date.fromisoformat(etat["derniere_date"])
jour = st.date_input(
    "Jour à prévoir",
    value=date(2017, 8, 15) if premiere <= date(2017, 8, 15) <= derniere else derniere,
    min_value=premiere,
    max_value=derniere,
)
st.caption("Les dates à partir du 1er juillet 2017 n'ont pas servi à l'entraînement (période de test).")

if st.button("Prévoir", type="primary"):
    try:
        r = httpx.post(
            f"{url}/v1/prevision",
            json={"date": jour.isoformat()},
            headers={"X-API-Key": cle} if cle else {},
            timeout=30,
        )
    except httpx.HTTPError:
        st.error("API injoignable.")
        st.stop()
    if r.status_code != 200:
        detail = r.json().get("detail")
        st.warning(f"L'API a refusé la demande (erreur {r.status_code}) : {detail}")
        st.stop()

    res = r.json()
    df = pd.DataFrame(res["heures"])
    df["heure"] = pd.to_datetime(df["heure"]).dt.strftime("%H:%M")
    df = df.set_index("heure")

    c1, c2, c3 = st.columns(3)
    c1.metric("Total prévu", f"{res['total_prevu_kwh']:,.0f} kWh".replace(",", " "))
    c2.metric("Pic prévu", f"{res['pic']['prevision_kwh']:.0f} kWh", f"à {res['pic']['heure'][-5:]}",
              delta_color="off")
    if df["reel_kwh"].notna().all():
        mae = (df["prevision_kwh"] - df["reel_kwh"]).abs().mean()
        mae_base = (df["baseline_kwh"] - df["reel_kwh"]).abs().mean()
        c3.metric("Erreur moyenne (MAE) du jour", f"{mae:.1f} kWh",
                  f"baseline : {mae_base:.1f} kWh", delta_color="off")

    if res["periode"] != "test":
        st.info("Ce jour a servi à l'entraînement : la prévision paraît meilleure qu'en conditions réelles.")

    courbes = df.rename(columns={
        "prevision_kwh": "Prévision",
        "reel_kwh": "Consommation réelle",
        "baseline_kwh": "Baseline (J-7)",
    })
    st.subheader(f"{res['batiment']} · {res['date']} · modèle : {res['modele']}")
    st.line_chart(courbes, y_label="kWh", x_label="heure")
    with st.expander("Tableau heure par heure"):
        st.dataframe(courbes, use_container_width=True)
