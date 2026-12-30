"""Tests de lire_mesure. Lancer : python3 -m unittest -v"""
import json
import unittest

from inserer import lire_mesure


class TestLireMesure(unittest.TestCase):
    def test_ligne_valide(self):
        resultat = lire_mesure('{"capteur": "salle1-temp", "valeur": 24.5}')
        self.assertEqual(resultat, ("salle1-temp", 24.5))

    def test_valeur_impossible_acceptee(self):
        # Une valeur étrange est conservée : c'est la preuve d'une panne.
        resultat = lire_mesure('{"capteur": "salle1-temp", "valeur": 200}')
        self.assertEqual(resultat, ("salle1-temp", 200))

    def test_json_coupe(self):
        with self.assertRaises(json.JSONDecodeError):
            lire_mesure('{"capteur": "salle1-te')

    def test_champ_manquant(self):
        with self.assertRaises(KeyError):
            lire_mesure('{"capteur": "salle1-temp"}')

    def test_valeur_texte(self):
        with self.assertRaises(ValueError):
            lire_mesure('{"capteur": "salle1-temp", "valeur": "abc"}')

    def test_valeur_nan(self):
        with self.assertRaises(ValueError):
            lire_mesure('{"capteur": "salle1-temp", "valeur": NaN}')

    def test_nom_pas_texte(self):
        with self.assertRaises(TypeError):
            lire_mesure('{"capteur": 5, "valeur": 1}')


if __name__ == "__main__":
    unittest.main()
