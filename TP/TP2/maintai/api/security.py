"""Authentification par clé API, transmise dans l'en-tête X-API-Key."""
import secrets

from fastapi import Header, HTTPException, status

from maintai.config import get_settings


def require_api_key(x_api_key: str | None = Header(default=None)) -> None:
    """Refuse la requête si la clé est absente ou fausse."""
    cle_attendue = get_settings().api_key
    if cle_attendue is None:
        # Le serveur n'a pas de clé : c'est une erreur de configuration, pas la faute du client
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="MAINTAI_API_KEY n'est pas configurée : relancez uvicorn avec --env-file .env",
        )
    # compare_digest met le même temps quelle que soit la position du premier caractère faux
    if x_api_key is None or not secrets.compare_digest(x_api_key, cle_attendue):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Clé API absente ou invalide",
        )
