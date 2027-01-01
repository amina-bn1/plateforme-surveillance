"""Décide si une mesure est normale, une anomalie ou une panne.

Ce fichier ne connaît ni la base ni l'API : on pourra le remplacer par un modèle.
"""
from statistics import median

# Nombre de mesures pareilles et consécutives pour confirmer un état.
NB_CONFIRMATIONS = 3

# Z-score : nombre de mesures passées à consulter, et minimum de valeurs
# normales qu'il faut y trouver pour pouvoir le calculer.
TAILLE_REFERENCE = 60
REFERENCE_MINIMUM = 20
# Plus petite variation acceptée, dans l'unité du capteur.
ECART_MINIMUM = 0.5
# Constante statistique : rend l'écart médian comparable à un écart-type.
FACTEUR_ECART_MEDIAN = 0.6745


def classer_valeur(valeur, min_possible, max_possible, seuil):
    """Retourne "normale", "anomalie" ou "panne".

    max_possible vaut None si le capteur n'a pas de maximum fixe.
    """
    if valeur < min_possible:
        return "panne"
    elif max_possible is not None and valeur > max_possible:
        return "panne"
    elif valeur > seuil:
        return "anomalie"
    else:
        return "normale"


def confirmer_etat_capteur(classements, nombre=NB_CONFIRMATIONS):
    """Retourne "anomalie", "panne" ou "normale" selon les dernières mesures."""
    derniers = classements[-nombre:]
    if derniers.count("normale") == nombre:
        return "normale"
    if derniers.count("anomalie") == nombre:
        return "anomalie"
    if derniers.count("panne") == nombre:
        return "panne"
    return "aucune confirmation"

def choisir_action_alerte(etat, alerte_ouverte):
    """Dit quoi faire de l'alerte du capteur.

    alerte_ouverte vaut "anomalie", "panne" ou None.
    """
    rien_a_changer = (
        etat == "aucune confirmation"
        or etat == alerte_ouverte
        or (etat == "normale" and alerte_ouverte is None)
    )
    if rien_a_changer:
        return "rien"
    if etat == "normale":
        return "fermer"
    if alerte_ouverte is None:
        return "ouvrir"
    return "fermer puis ouvrir"


def est_fige(valeurs, nombre):
    """Dit si les dernières valeurs sont toutes identiques.

    nombre vaut None si cette vérification est désactivée pour le capteur.
    """
    if nombre is None or len(valeurs) < nombre:
        return False
    return len(set(valeurs[-nombre:])) == 1


def est_saut_brusque(precedente, valeur, saut_max):
    """Dit si la valeur a changé trop vite depuis la mesure précédente."""
    if precedente is None or saut_max is None:
        return False
    return abs(valeur - precedente) > saut_max


def calculer_z_score(valeur, reference):
    """Mesure à quel point une valeur est loin des valeurs habituelles.

    C'est la version robuste du Z-score : elle utilise la médiane au lieu de
    la moyenne, pour qu'une valeur extrême ne fausse pas la référence.
    """
    mediane = median(reference)
    ecart = median(abs(v - mediane) for v in reference)
    # Sans ce minimum, un capteur très stable donnerait une division par zéro.
    ecart = max(ecart, ECART_MINIMUM)
    return FACTEUR_ECART_MEDIAN * (valeur - mediane) / ecart


def classer_selon_limites(valeur, capteur):
    """Classe une valeur avec les limites inscrites dans la fiche du capteur."""
    return classer_valeur(
        valeur, capteur["min_possible"], capteur["max_possible"], capteur["seuil"]
    )


def classer_mesure(valeur, precedente, reference, capteur):
    """Classe une mesure et explique pourquoi. Retourne (classement, raison)."""
    classement = classer_selon_limites(valeur, capteur)
    if classement == "panne":
        return "panne", "valeur impossible pour ce capteur"
    if est_saut_brusque(precedente, valeur, capteur["saut_max"]):
        return "panne", "sauts brusques"
    if classement == "anomalie":
        return "anomalie", "seuil dépassé"
    if capteur["z_max"] is not None and len(reference) >= REFERENCE_MINIMUM:
        if abs(calculer_z_score(valeur, reference)) > capteur["z_max"]:
            return "anomalie", "valeur inhabituelle"
    return "normale", ""


def evaluer(valeurs, capteur, nombre=NB_CONFIRMATIONS):
    """Décide de l'état du capteur à partir de ses valeurs, en ordre de temps.

    Retourne (état, raison).
    """
    if est_fige(valeurs, capteur["fige_apres"]):
        return "panne", "capteur figé"

    # Les mesures à juger ne font pas partie de la référence, et la référence
    # garde seulement les valeurs normales : sinon, après une longue surchauffe,
    # le retour à la normale semblerait inhabituel.
    debut = max(len(valeurs) - nombre, 0)
    reference = [
        v
        for v in valeurs[:debut]
        if classer_selon_limites(v, capteur) == "normale"
    ]

    classements = []
    raison = ""
    for i in range(debut, len(valeurs)):
        precedente = valeurs[i - 1] if i > 0 else None
        classement, raison = classer_mesure(valeurs[i], precedente, reference, capteur)
        classements.append(classement)
    return confirmer_etat_capteur(classements, nombre), raison
