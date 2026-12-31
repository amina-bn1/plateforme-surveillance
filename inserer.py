"""Accès à la base : ouvre la connexion et insère une mesure."""
import os
import psycopg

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


def ouvrir_connexion():
    """Ouvre la connexion à la base. Utilisée ici et dans api.py."""
    return psycopg.connect(
        host="127.0.0.1", port=5433, user="postgres",
        password=os.environ["POSTGRES_PASSWORD"], autocommit=True,
    )

