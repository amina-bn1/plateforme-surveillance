"""API qui reçoit les mesures par HTTP et les enregistre dans PostgreSQL.

Lancer : fastapi dev api.py
"""
import os
import secrets

import psycopg
from fastapi import Depends, FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, Field

from alertes import traiter_mesure
from inserer import ouvrir_connexion

# L'API refuse de démarrer sans clé : sinon, une clé vide serait acceptée.
CLE_API = os.environ.get("API_KEY", "")
if not CLE_API:
    raise RuntimeError("API_KEY est absente : charge le fichier .env")

app = FastAPI(title="Plateforme de surveillance")
entete_cle = APIKeyHeader(name="X-API-Key", auto_error=False)


class Mesure(BaseModel):
    """Le JSON attendu. FastAPI répond 422 si une règle n'est pas respectée."""

    # Le motif refuse le caractère nul, que PostgreSQL n'accepte pas.
    capteur: str = Field(min_length=1, max_length=100, pattern=r"^[^\x00]+$")
    # strict : "24.5" et true sont refusés. NaN et l'infini aussi.
    # 200 °C passe : une valeur impossible est la preuve d'une panne.
    valeur: float = Field(strict=True, allow_inf_nan=False)


def verifier_cle(cle: str | None = Depends(entete_cle)):
    """Refuse la demande si la clé est absente ou mauvaise."""
    # compare_digest prend le même temps que la clé soit presque bonne ou non.
    if cle is None or not secrets.compare_digest(cle.encode(), CLE_API.encode()):
        raise HTTPException(status_code=401, detail="clé d'API absente ou invalide")


@app.exception_handler(RequestValidationError)
def repondre_donnees_invalides(requete, erreur):
    """Dit quel champ pose problème, sans renvoyer la valeur reçue.
    Exemple: une valeur comme NaN ne peut pas être réécrite en JSON.
    """
    details = []
    for e in erreur.errors():
        champ = str(e["loc"][-1])

        if e["type"] == "json_invalid":
            champ = "json"

        details.append({"champ": champ, "message": e["msg"]})

    return JSONResponse(status_code=422, content={"detail": details})


@app.get("/sante")
def lire_sante():
    """Dit si l'API fonctionne et si la base répond."""
    try:
        with ouvrir_connexion() as connexion:
            connexion.execute("SELECT 1")
    except psycopg.OperationalError:
        raise HTTPException(status_code=503, detail="Base de données indisponible")
    return {"statut": "ok"}


@app.post("/mesures", status_code=201, dependencies=[Depends(verifier_cle)])
def recevoir_mesure(mesure: Mesure):
    try:
        with ouvrir_connexion() as connexion:
            alerte = traiter_mesure(connexion, mesure.capteur, mesure.valeur)
    #Les erreurs pythons deviennent des status code
    except ValueError as erreur:
        raise HTTPException(status_code=404, detail=str(erreur))
    except psycopg.OperationalError:
        raise HTTPException(status_code=503, detail="base de données inaccessible")
    return {"alerte": alerte}
