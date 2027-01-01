"""Relie la détection à la base : ouvre et ferme les alertes."""
from psycopg.rows import dict_row

from detection import NB_CONFIRMATIONS, TAILLE_REFERENCE, choisir_action_alerte, evaluer
from inserer import inserer_mesure

# Les mesures à juger, plus celles qui servent de référence au Z-score.
NB_VALEURS = TAILLE_REFERENCE + NB_CONFIRMATIONS
# On accepte des mesures jusqu'à deux fois plus vieilles que prévu, au cas où
# quelques envois auraient manqué.
MARGE_RETARD = 2
# Un capteur est muet après ce nombre d'envois manqués.
ENVOIS_MANQUES = 3


def verrouiller_capteur(connexion, nom_capteur):
    """Lit la fiche du capteur et la réserve jusqu'à la fin de la transaction.

    Si deux mesures du même capteur arrivent ensemble, la deuxième attend :
    sinon, chacune pourrait ouvrir sa propre alerte.
    """
    curseur = connexion.cursor(row_factory=dict_row)
    capteur = curseur.execute(
        "SELECT * FROM capteurs WHERE nom = %s FOR UPDATE", (nom_capteur,)
    ).fetchone()
    if capteur is None:
        raise ValueError(f"capteur inconnu : {nom_capteur}")
    return capteur


def lire_dernieres_valeurs(connexion, capteur):
    """Retourne les valeurs récentes, de la plus ancienne à la plus récente.

    Les mesures trop vieilles sont exclues : après une longue coupure, elles
    ne disent plus rien de l'état actuel.
    """
    nombre = max(NB_VALEURS, capteur["fige_apres"] or 0)
    lignes = connexion.execute(
        """
        SELECT valeur FROM mesures
        WHERE capteur_id = %s AND horodatage > now() - make_interval(secs => %s)
        ORDER BY horodatage DESC, id DESC
        LIMIT %s
        """,
        (capteur["id"], MARGE_RETARD * nombre * capteur["intervalle_s"], nombre),
    ).fetchall()
    return [ligne[0] for ligne in reversed(lignes)]


def mettre_a_jour_alerte(connexion, capteur, etat, valeur, message):
    """Applique la décision. Retourne True si une alerte est en cours."""
    ligne = connexion.execute(
        "SELECT type FROM alertes WHERE capteur_id = %s AND fin IS NULL",
        (capteur["id"],),
    ).fetchone()
    alerte_ouverte = ligne[0] if ligne else None

    action = choisir_action_alerte(etat, alerte_ouverte)
    if action in ("fermer", "fermer puis ouvrir"):
        connexion.execute(
            "UPDATE alertes SET fin = now() WHERE capteur_id = %s AND fin IS NULL",
            (capteur["id"],),
        )
    if action in ("ouvrir", "fermer puis ouvrir"):
        connexion.execute(
            "INSERT INTO alertes (capteur_id, type, valeur, message)"
            " VALUES (%s, %s, %s, %s)",
            (capteur["id"], etat, valeur, message),
        )

    if action == "rien":
        return alerte_ouverte is not None
    return action != "fermer"


def traiter_mesure(connexion, nom_capteur, valeur):
    """Enregistre une mesure, puis met à jour l'alerte du capteur.

    La transaction garantit que tout est enregistré, ou rien.
    """
    with connexion.transaction():
        capteur = verrouiller_capteur(connexion, nom_capteur)
        inserer_mesure(connexion, nom_capteur, valeur)
        valeurs = lire_dernieres_valeurs(connexion, capteur)
        etat, raison = evaluer(valeurs, capteur)
        return mettre_a_jour_alerte(connexion, capteur, etat, valeur, raison)


def signaler_capteurs_muets(connexion):
    """Ouvre une alerte de panne pour chaque capteur muet. Retourne leurs noms.

    Un capteur qui n'a jamais rien envoyé est jugé depuis sa création.
    """
    noms = connexion.execute(
        "SELECT nom FROM capteurs WHERE actif ORDER BY nom"
    ).fetchall()
    muets = []
    for (nom,) in noms:
        with connexion.transaction():
            capteur = verrouiller_capteur(connexion, nom)
            est_muet = connexion.execute(
                """
                SELECT COALESCE(max(horodatage), %s) < now() - make_interval(secs => %s)
                FROM mesures WHERE capteur_id = %s
                """,
                (
                    capteur["cree_le"],
                    ENVOIS_MANQUES * capteur["intervalle_s"],
                    capteur["id"],
                ),
            ).fetchone()[0]
            if est_muet:
                mettre_a_jour_alerte(connexion, capteur, "panne", None, "capteur muet")
                muets.append(nom)
    return muets
