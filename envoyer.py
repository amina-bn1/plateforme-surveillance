"""Lit des mesures JSON sur l'entrée standard et les envoie à l'API.

Essai : python3 simulateur.py | python3 envoyer.py
"""
import os
import sys

import httpx

URL_API = os.environ.get("URL_API", "http://127.0.0.1:8000/mesures")


def envoyer_ligne(client, ligne):
    """Envoie une ligne telle quelle : c'est l'API qui la valide."""
    reponse = client.post(URL_API, content=ligne.encode())
    if reponse.status_code == 201:
        suffixe = "  ← ALERTE en cours" if reponse.json()["alerte"] else ""
        print("envoyé :", ligne.strip() + suffixe)
    else:
        print("refusé :", reponse.status_code, reponse.text, file=sys.stderr)


def main():
    entetes = {
        "X-API-Key": os.environ["API_KEY"],
        "Content-Type": "application/json",
    }
    with httpx.Client(headers=entetes, timeout=5) as client:
        for ligne in sys.stdin:
            try:
                envoyer_ligne(client, ligne)
            except httpx.HTTPError as erreur:
                # API arrêtée ou trop lente : cette mesure est perdue,
                # mais les suivantes seront quand même envoyées.
                print("envoi impossible :", repr(erreur), file=sys.stderr)


if __name__ == "__main__":
    main()
