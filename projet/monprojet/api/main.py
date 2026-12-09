"""API de prévision de la consommation électrique.

Lancement : uvicorn monprojet.api.main:app --reload --env-file .env
"""
from contextlib import asynccontextmanager

from fastapi import APIRouter, Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from monprojet import __version__, config
from monprojet.api.schemas import DemandePrevision, HealthOut, PrevisionOut
from monprojet.api.securite import exiger_cle_api
from monprojet.predict import DateHorsDonnees, Previsionniste

etat: dict = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Le modèle et l'historique sont chargés une seule fois, au démarrage
    try:
        etat["previsionniste"] = Previsionniste.charger()
    except FileNotFoundError:
        etat["previsionniste"] = None  # l'API démarre quand même ; /health le signale
    yield
    etat.clear()


app = FastAPI(
    title="API Prévision consommation électrique",
    version=__version__,
    description="Prévision heure par heure de la consommation électrique d'un bâtiment.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.origines_cors(),
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "X-API-Key"],
)


@app.get("/health", response_model=HealthOut)
def health() -> HealthOut:
    prev = etat.get("previsionniste")
    if prev is None:
        return HealthOut(status="ok", modele_charge=False)
    premiere, derniere = prev.dates_disponibles()
    return HealthOut(status="ok", modele_charge=True, premiere_date=premiere, derniere_date=derniere)


router = APIRouter(prefix="/v1", dependencies=[Depends(exiger_cle_api)])


@router.post("/prevision", response_model=PrevisionOut)
def prevision(demande: DemandePrevision) -> PrevisionOut:
    prev = etat.get("previsionniste")
    if prev is None:
        raise HTTPException(
            status_code=503,
            detail="Modèle non chargé : lancez python -m monprojet.train puis redémarrez l'API.",
        )
    try:
        return PrevisionOut(**prev.prevoir(demande.date))
    except DateHorsDonnees as erreur:
        raise HTTPException(status_code=404, detail=str(erreur)) from erreur


app.include_router(router)
