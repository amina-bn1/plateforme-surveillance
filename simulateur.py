"""Invente des mesures et les affiche en JSON, une par ligne.

Essai : python3 simulateur.py
"""

import json
import random
import time

INTERVALLE_S = 5
NOM_CAPTEUR = "salle1-temp"


def generer_temperature():
    """Retourne une température plausible pour un local."""
    return round(random.uniform(20, 24), 1)


def main():
    while True:
        mesure = {"capteur": NOM_CAPTEUR, "valeur": generer_temperature()}
        print(json.dumps(mesure), flush=True)
        time.sleep(INTERVALLE_S)


if __name__ == "__main__":
    main()
