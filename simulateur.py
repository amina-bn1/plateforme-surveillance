"""Invente des mesures et les affiche en JSON, une par ligne.

Essai : python3 simulateur.py
Autres scénarios : python3 simulateur.py surchauffe (ou pic, panne, fige)
"""

import argparse
import json
import random
import time

INTERVALLE_S = 5
NOM_CAPTEUR = "salle1-temp"

# Températures normales du local, en °C.
TEMPERATURE_MIN = 20
TEMPERATURE_MAX = 24

# Les mesures sont numérotées à partir de 0.
DEBUT_PROBLEME = 5
FIN_SURCHAUFFE = 25
FIN_PANNE = 15

HAUSSE_PAR_MESURE = 3
TEMPERATURE_SURCHAUFFE = 45
VARIATION = 0.5
TEMPERATURE_PIC = 32.0
VALEUR_IMPOSSIBLE = 200.0
VALEUR_FIGEE = 22.0


def generer_temperature():
    """Retourne une température plausible pour un local."""
    return round(random.uniform(TEMPERATURE_MIN, TEMPERATURE_MAX), 1)


def generer_valeur(scenario, numero):
    """Retourne la valeur de la mesure, selon le scénario et son numéro."""
    if scenario == "surchauffe" and DEBUT_PROBLEME <= numero < FIN_SURCHAUFFE:
        # Monte à chaque mesure, puis reste autour de la température maximale.
        nb_hausses = numero - DEBUT_PROBLEME + 1
        temperature = TEMPERATURE_MAX + HAUSSE_PAR_MESURE * nb_hausses
        temperature = min(temperature, TEMPERATURE_SURCHAUFFE)
        return round(temperature + random.uniform(-VARIATION, VARIATION), 1)
    if scenario == "pic" and numero == DEBUT_PROBLEME:
        return TEMPERATURE_PIC
    if scenario == "panne" and DEBUT_PROBLEME <= numero < FIN_PANNE:
        return VALEUR_IMPOSSIBLE
    if scenario == "fige" and numero >= DEBUT_PROBLEME:
        return VALEUR_FIGEE
    return generer_temperature()


def main():
    analyseur = argparse.ArgumentParser(description="Simule un capteur de température.")
    analyseur.add_argument(
        "scenario",
        nargs="?",
        default="normal",
        choices=["normal", "surchauffe", "pic", "panne", "fige"],
    )
    scenario = analyseur.parse_args().scenario

    numero = 0
    while True:
        mesure = {"capteur": NOM_CAPTEUR, "valeur": generer_valeur(scenario, numero)}
        print(json.dumps(mesure), flush=True)
        numero += 1
        time.sleep(INTERVALLE_S)


if __name__ == "__main__":
    main()
