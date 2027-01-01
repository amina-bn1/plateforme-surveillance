"""Vérifie régulièrement si un capteur est devenu muet.

Un capteur muet n'envoie rien, donc l'API n'est jamais appelée : il faut un
programme séparé qui regarde l'heure de la dernière mesure.

Lancer : python3 surveillant.py
"""
import sys
import time

import psycopg

from alertes import signaler_capteurs_muets
from inserer import ouvrir_connexion

INTERVALLE_S = 5


def main():
    deja_muets = []
    while True:
        try:
            with ouvrir_connexion() as connexion:
                muets = signaler_capteurs_muets(connexion)
            if muets != deja_muets:
                print("capteurs muets :", ", ".join(muets) or "aucun", flush=True)
            deja_muets = muets
        except psycopg.OperationalError as erreur:
            print("base inaccessible :", erreur, file=sys.stderr)
        time.sleep(INTERVALLE_S)


if __name__ == "__main__":
    main()
