"""Lit des mesures JSON sur l'entrée standard et les insère dans PostgreSQL."""
import json
import sys
import os
import psycopg
import math

def lire_mesure(ligne):
    """Transforme une ligne JSON en (nom du capteur, valeur)."""
    donnees = json.loads(ligne)
    nom_capteur = donnees["capteur"]
    valeur = float(donnees["valeur"])

    if not isinstance(nom_capteur, str):
        raise TypeError("le nom du capteur doit être du texte")
    if not math.isfinite(valeur):
        raise ValueError("la valeur de la mesure doit être un nombre")
    
    return nom_capteur, valeur

def inserer_mesure(connexion, nom_capteur, valeur):
    """Trouve l'id du capteur, puis ajoute une ligne dans mesures."""
    resultat = connexion.execute(
        "SELECT id FROM capteurs WHERE nom = %s", (nom_capteur,)
    ).fetchone()
    if resultat is None:
        raise ValueError(f"capteur inconnu : {nom_capteur}")
    
    capteur_id = resultat[0]
    connexion.execute(
        "INSERT INTO mesures (capteur_id, valeur) VALUES (%s, %s)",
        (capteur_id, valeur),
    )


def main():
    connexion = psycopg.connect(
        host="127.0.0.1", port=5433, user="postgres",
        password=os.environ["POSTGRES_PASSWORD"], autocommit=True,
    )
    for ligne in sys.stdin:
        try:
            nom_capteur, valeur = lire_mesure(ligne)
            inserer_mesure(connexion,nom_capteur,valeur)
            print("reçu :", nom_capteur, valeur)
        except (json.JSONDecodeError, KeyError,ValueError,TypeError) as erreur:
            print("ligne ignorée :", repr(erreur), file=sys.stderr)


if __name__ == "__main__":
    main()
