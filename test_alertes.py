"""Tests d'intégration : de vraies mesures dans une vraie base temporaire.

Ils sont ignorés si PostgreSQL ou le mot de passe ne sont pas disponibles.
"""
import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

import psycopg

from alertes import signaler_capteurs_muets, traiter_mesure
from inserer import ouvrir_connexion

SCHEMA = Path(__file__).with_name("schema.sql").read_text()
BASE = f"test_surveillance_{os.getpid()}"
NORMALES = [21.0, 22.5, 23.0, 21.5, 22.0]


class TestAlertes(unittest.TestCase):
    def setUp(self):
        """Crée une base neuve pour chaque test, et la supprime après."""
        try:
            admin = ouvrir_connexion()
        except (KeyError, psycopg.OperationalError) as erreur:
            self.skipTest(f"base inaccessible : {erreur!r}")
        self.addCleanup(admin.close)
        admin.execute(f"CREATE DATABASE {BASE}")
        self.addCleanup(admin.execute, f"DROP DATABASE {BASE} WITH (FORCE)")

        # psycopg lit le nom de la base dans PGDATABASE.
        patch.dict(os.environ, {"PGDATABASE": BASE}).start()
        self.addCleanup(patch.stopall)
        self.connexion = ouvrir_connexion()
        self.addCleanup(self.connexion.close)
        self.connexion.execute(SCHEMA)

    def envoyer(self, valeurs):
        for valeur in valeurs:
            alerte = traiter_mesure(self.connexion, "salle1-temp", valeur)
        return alerte

    def alertes(self):
        """Retourne (type, message, terminée) pour chaque alerte."""
        return self.connexion.execute(
            "SELECT type, message, fin IS NOT NULL FROM alertes ORDER BY id"
        ).fetchall()

    def vieillir_les_mesures(self):
        self.connexion.execute(
            "UPDATE mesures SET horodatage = horodatage - INTERVAL '1 hour'"
        )

    def test_une_surchauffe_cree_une_seule_alerte(self):
        self.assertFalse(self.envoyer(NORMALES))
        self.assertTrue(self.envoyer([27, 33, 39] + [45, 45.5] * 20))
        self.assertEqual(self.alertes(), [("anomalie", "seuil dépassé", False)])
        self.assertFalse(self.envoyer([38, 30] + NORMALES))
        self.assertEqual(self.alertes(), [("anomalie", "seuil dépassé", True)])

    def test_un_pic_ne_cree_rien(self):
        self.envoyer(NORMALES + [32] + NORMALES)
        self.assertEqual(self.alertes(), [])

    def test_une_valeur_impossible_est_une_panne(self):
        self.envoyer(NORMALES + [200] * 10)
        self.assertEqual(
            self.alertes(), [("panne", "valeur impossible pour ce capteur", False)]
        )

    def test_une_surchauffe_puis_une_panne(self):
        self.envoyer([22, 31, 36, 41] + [200] * 3)
        self.assertEqual(
            [(type_, finie) for type_, _, finie in self.alertes()],
            [("anomalie", True), ("panne", False)],
        )

    def test_capteur_muet_puis_revenu(self):
        self.envoyer(NORMALES)
        self.assertEqual(signaler_capteurs_muets(self.connexion), [])
        self.vieillir_les_mesures()
        for _ in range(3):  # une seule alerte, même après plusieurs vérifications
            self.assertEqual(signaler_capteurs_muets(self.connexion), ["salle1-temp"])
        self.assertEqual(self.alertes(), [("panne", "capteur muet", False)])
        self.envoyer(NORMALES)
        self.assertEqual(self.alertes(), [("panne", "capteur muet", True)])

    def test_capteur_qui_n_a_jamais_rien_envoye(self):
        self.connexion.execute("UPDATE capteurs SET cree_le = now() - INTERVAL '1 day'")
        self.assertEqual(len(signaler_capteurs_muets(self.connexion)), 2)

    def test_capteur_inactif_jamais_muet(self):
        self.connexion.execute(
            "UPDATE capteurs SET cree_le = now() - INTERVAL '1 day', actif = FALSE"
        )
        self.assertEqual(signaler_capteurs_muets(self.connexion), [])

    def test_mesures_avant_une_coupure_ignorees(self):
        self.envoyer([22, 31, 36])
        self.vieillir_les_mesures()
        self.assertFalse(self.envoyer([41]))

    def test_capteur_inconnu(self):
        with self.assertRaises(ValueError):
            traiter_mesure(self.connexion, "salle9-temp", 24)

    def test_mesures_en_meme_temps(self):
        def envoyer_une(_):
            with ouvrir_connexion() as connexion:
                traiter_mesure(connexion, "salle1-temp", 200)

        with ThreadPoolExecutor(8) as fils:
            list(fils.map(envoyer_une, range(24)))
        self.assertEqual(len(self.alertes()), 1)


if __name__ == "__main__":
    unittest.main()
