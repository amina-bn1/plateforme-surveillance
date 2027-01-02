"""Tests de l'API, sans vraie base de données.

Lancer : python3 -m unittest -v
"""
import os
import unittest
from unittest.mock import patch

import psycopg
from fastapi.testclient import TestClient

os.environ["API_KEY"] = "cle-de-test"  # avant l'import : api.py la lit au départ
import api

CLE = {"X-API-Key": "cle-de-test"}


class TestApi(unittest.TestCase):
    def setUp(self):
        # On remplace la base par des doublures, pour tester l'API seule.
        self.connexion = patch("api.ouvrir_connexion").start()
        self.traiter = patch("api.traiter_mesure", return_value=False).start()
        self.addCleanup(patch.stopall)
        self.client = TestClient(api.app)

    def envoyer(self, texte, entetes=CLE):
        entetes = {"Content-Type": "application/json", **entetes}
        return self.client.post("/mesures", content=texte, headers=entetes)

    def verifier_refus(self, texte):
        self.assertEqual(self.envoyer(texte).status_code, 422)
        self.traiter.assert_not_called()

    def test_sante(self):
        self.assertEqual(self.client.get("/sante").status_code, 200)

    def test_sante_sans_base(self):
        self.connexion.side_effect = psycopg.OperationalError("Base de données indisponible")
        self.assertEqual(self.client.get("/sante").status_code, 503)

    def test_mesure_valide(self):
        reponse = self.envoyer('{"capteur": "salle1-temp", "valeur": 24.5}')
        self.assertEqual(reponse.status_code, 201)
        self.assertEqual(self.traiter.call_args.args[1:], ("salle1-temp", 24.5))

    def test_valeur_impossible_acceptee(self):
        reponse = self.envoyer('{"capteur": "salle1-temp", "valeur": 200}')
        self.assertEqual(reponse.status_code, 201)

    def test_reponse_dit_si_une_alerte_est_en_cours(self):
        texte = '{"capteur": "salle1-temp", "valeur": 45}'
        self.assertEqual(self.envoyer(texte).json(), {"alerte": False})
        self.traiter.return_value = True
        self.assertEqual(self.envoyer(texte).json(), {"alerte": True})

    def test_cle_absente(self):
        reponse = self.envoyer('{"capteur": "salle1-temp", "valeur": 24}', {})
        self.assertEqual(reponse.status_code, 401)
        self.traiter.assert_not_called()

    def test_mauvaise_cle(self):
        reponse = self.envoyer(
            '{"capteur": "salle1-temp", "valeur": 24}', {"X-API-Key": "non"}
        )
        self.assertEqual(reponse.status_code, 401)
        self.traiter.assert_not_called()

    def test_json_coupe(self):
        self.verifier_refus('{"capteur": "salle1-te')

    def test_champ_manquant(self):
        self.verifier_refus('{"capteur": "salle1-temp"}')

    def test_valeur_texte(self):
        self.verifier_refus('{"capteur": "salle1-temp", "valeur": "24.5"}')

    def test_valeur_null(self):
        self.verifier_refus('{"capteur": "salle1-temp", "valeur": null}')

    def test_valeur_nan(self):
        self.verifier_refus('{"capteur": "salle1-temp", "valeur": NaN}')

    def test_nom_pas_texte(self):
        self.verifier_refus('{"capteur": 5, "valeur": 1}')

    def test_capteur_inconnu(self):
        self.traiter.side_effect = ValueError("capteur inconnu : salle9-temp")
        reponse = self.envoyer('{"capteur": "salle9-temp", "valeur": 24}')
        self.assertEqual(reponse.status_code, 404)

    def test_base_inaccessible(self):
        self.connexion.side_effect = psycopg.OperationalError()
        reponse = self.envoyer('{"capteur": "salle1-temp", "valeur": 24}')
        self.assertEqual(reponse.status_code, 503)

    def test_json_coupe_nomme_le_probleme(self):
        reponse = self.envoyer('{"capteur": "salle1-te')
        self.assertEqual(reponse.json()["detail"][0]["champ"], "json")

if __name__ == "__main__":
    unittest.main()
