"""Accès à la base : ouvre la connexion et insère une mesure."""
import os
import psycopg

HOTE_BD = os.environ.get("HOTE_BD", "127.0.0.1")
PORT_BD = os.environ.get("PORT_BD", "5433")
UTILISATEUR_BD = os.environ.get("UTILISATEUR_BD", "postgres")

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
    """Ouvre la connexion à la base.

    Dans Docker, l'API et le surveillant ont leur propre compte. Sans
    MOT_DE_PASSE_BD, on utilise celui de postgres, comme pour les tests.
    """
    mot_de_passe = os.environ.get("MOT_DE_PASSE_BD") or os.environ["POSTGRES_PASSWORD"]
    return psycopg.connect(
        host=HOTE_BD, port=PORT_BD, user=UTILISATEUR_BD,
        password=mot_de_passe, autocommit=True,
        # Sinon, PostgreSQL cherche une base qui porte le nom de l'utilisateur.
        dbname=os.environ.get("PGDATABASE", "postgres"),
    )

