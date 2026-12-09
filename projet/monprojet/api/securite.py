"""La clé API : chaque client présente sa clé dans l'en-tête X-API-Key."""
import secrets

from fastapi import Header, HTTPException, status

from monprojet import config


def exiger_cle_api(x_api_key: str | None = Header(default=None)) -> None:
    """Refuse la requête si la clé est absente ou fausse."""
    cle_attendue = config.cle_api()
    if not cle_attendue:
        # Le serveur n'a pas de clé : erreur de configuration, pas la faute du client
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="API_KEY n'est pas configurée : lancez uvicorn avec --env-file .env",
        )
    # compare_digest met le même temps quelle que soit la position du premier caractère faux
    if x_api_key is None or not secrets.compare_digest(x_api_key, cle_attendue):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Clé API absente ou invalide",
        )
