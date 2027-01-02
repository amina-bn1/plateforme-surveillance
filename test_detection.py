"""Tests de la détection. Lancer : python3 -m unittest test_detection -v"""
import unittest

from detection import (
    calculer_z_score,
    classer_valeur,
    confirmer_etat_capteur,
    choisir_action_alerte,
    est_fige,
    evaluer,
)

CAPTEUR = {
    "min_possible": 0,
    "max_possible": 50,
    "seuil": 30,
    "saut_max": 10,
    "fige_apres": 60,
    "z_max": 3.5,
}
NORMALES = [21.0, 22.5, 23.0, 21.5, 22.0] * 6


class TestClasserValeur(unittest.TestCase):
    # Ordre des arguments : valeur, min_possible, max_possible, seuil

    def test_normale(self):
        self.assertEqual(classer_valeur(22, 0, 50, 30), "normale")

    def test_anomalie(self):
        self.assertEqual(classer_valeur(45, 0, 50, 30), "anomalie")

    def test_panne_trop_haut(self):
        self.assertEqual(classer_valeur(200, 0, 50, 30), "panne")

    def test_panne_trop_bas(self):
        self.assertEqual(classer_valeur(-5, 0, 50, 30), "panne")

    def test_sans_maximum(self):
        # Comme machine1-charge, qui n'a pas de maximum fixe.
        self.assertEqual(classer_valeur(12, 0, None, 8), "anomalie")

    def test_limites_exactes(self):
        # 50 est encore mesurable, et 30 ne dépasse pas le seuil.
        self.assertEqual(classer_valeur(50, 0, 50, 30), "anomalie")
        self.assertEqual(classer_valeur(30, 0, 50, 30), "normale")

class TestConfirmerEtatCapteur(unittest.TestCase):
    def test_trois_normales(self):
        self.assertEqual(confirmer_etat_capteur(["normale"] * 3), "normale")

    def test_deux_anomalies_ne_suffisent_pas(self):
        self.assertEqual(confirmer_etat_capteur(["anomalie"] * 2), "aucune confirmation")

    def test_regarde_seulement_les_trois_dernieres(self):
        self.assertEqual(confirmer_etat_capteur(["normale", "panne", "panne", "panne"]), "panne")


class TestChoisirActionAlerte(unittest.TestCase):
    def test_tous_les_cas(self):
        cas = [
            # état confirmé, alerte ouverte, action attendue
            ("anomalie", None, "ouvrir"),
            ("anomalie", "anomalie", "rien"),
            ("normale", "anomalie", "fermer"),
            ("aucune confirmation", "anomalie", "rien"),
            ("panne", "anomalie", "fermer puis ouvrir"),
            ("normale", None, "rien"),
        ]
        for etat, ouverte, attendu in cas:
            with self.subTest(etat=etat, ouverte=ouverte):
                self.assertEqual(choisir_action_alerte(etat, ouverte), attendu)


class TestEvaluer(unittest.TestCase):
    def etat(self, valeurs, **changements):
        return evaluer(valeurs, {**CAPTEUR, **changements})[0]

    def test_normal(self):
        self.assertEqual(self.etat(NORMALES), "normale")

    def test_aucune_mesure(self):
        self.assertEqual(self.etat([]), "aucune confirmation")

    def test_pic_isole(self):
        self.assertEqual(self.etat(NORMALES + [32, 22, 23]), "aucune confirmation")

    def test_surchauffe(self):
        self.assertEqual(self.etat(NORMALES + [31, 36, 41]), "anomalie")

    def test_retour_apres_une_longue_surchauffe(self):
        valeurs = NORMALES + [45.0, 45.5] * 20 + [40, 31, 22, 23, 22]
        self.assertEqual(self.etat(valeurs), "normale")

    def test_valeur_impossible(self):
        self.assertEqual(
            evaluer(NORMALES + [200] * 3, CAPTEUR),
            ("panne", "valeur impossible pour ce capteur"),
        )

    def test_sauts_brusques_repetes(self):
        self.assertEqual(
            evaluer(NORMALES + [40, 22, 40], CAPTEUR), ("panne", "sauts brusques")
        )

    def test_z_score_sous_le_seuil(self):
        # 28 ne dépasse pas 30, mais ce local n'atteint jamais 28.
        self.assertEqual(
            evaluer(NORMALES + [28] * 3, CAPTEUR), ("anomalie", "valeur inhabituelle")
        )

    def test_verifications_desactivees(self):
        self.assertEqual(self.etat(NORMALES + [28] * 3, z_max=None), "normale")

    def test_z_score_capteur_parfaitement_stable(self):
        self.assertEqual(calculer_z_score(22, [22] * 30), 0)

    def test_fige(self):
        self.assertFalse(est_fige([22] * 59, 60))
        self.assertTrue(est_fige([22] * 60, 60))
        self.assertFalse(est_fige([22] * 100, None))
        self.assertEqual(evaluer([22] * 60, CAPTEUR), ("panne", "capteur figé"))


if __name__ == "__main__":
    unittest.main()
