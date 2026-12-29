import os
import sys
import unittest

# Permet d'exécuter le test directement depuis la racine de mlops/
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.services.pdf_service import clean_arabic_text, parse_legal_info_heuristics


class TestPdfServiceFrenchAccents(unittest.TestCase):
    def test_clean_arabic_text_preserves_french_accents_and_nfc(self):
        # 'o' + accent circonflexe combinant (NFD) + texte arabe
        raw = "Ho\u0302tel & Re\u0301sidence (فندق) - He\u0301bergement"
        cleaned = clean_arabic_text(raw)
        self.assertEqual(cleaned, "Hôtel & Résidence - Hébergement")

    def test_activite_hotel_not_truncated_to_tel(self):
        sample = """
        Activité effectivement exercée : فندق ومطعم سياحي
        Hôtel et restauration touristique
        Siège Social : Boulevard Mohammed V, Marrakech
        """
        info = parse_legal_info_heuristics(sample)
        self.assertEqual(info["activite_statutaire"], "Hôtel et restauration touristique")
        self.assertEqual(info["activite_detaillee"], "Hôtel et restauration touristique")

    def test_activite_short_accented_word_hotel_and_nfd(self):
        # Cas limite : un seul mot court accentué ('Hôtel' = 5 caractères) en forme NFD
        sample = "Activité exercée : Ho\u0302tel (فندق)\nObjet : Tourisme"
        info = parse_legal_info_heuristics(sample)
        self.assertEqual(info["activite_statutaire"], "Hôtel")

    def test_activite_multiple_accented_words(self):
        sample = """
        Activité exercée :
        Hébergement touristique & pâtisserie
        Électricité, études et ingénierie
        Cadre réservé à l'administration
        """
        info = parse_legal_info_heuristics(sample)
        self.assertEqual(
            info["activite_statutaire"],
            "Hébergement touristique & pâtisserie, Électricité, études et ingénierie",
        )

    def test_denomination_starting_with_accented_letter(self):
        sample = "Dénomination (التسمية) : شمس Étoile du Sud SARL (نجمة الجنوب)\n"
        info = parse_legal_info_heuristics(sample)
        self.assertEqual(info["nom"], "Étoile du Sud SARL")

    def test_adresse_starting_with_accented_letter_dgi_and_rc(self):
        dgi_sample = """
        Domicile fiscal ou siège social
        Étage 3, Îlot 4, Quartier Industriel
        Casablanca
        Activité exercée : Hôtellerie
        """
        info_dgi = parse_legal_info_heuristics(dgi_sample)
        self.assertEqual(
            info_dgi["adresse_siege"],
            "Étage 3, Îlot 4, Quartier Industriel - Casablanca",
        )

        rc_sample = "\nSiège Social : العنوان Étage 2, Avenue des Forces Armées Royales, Rabat\nObjet : Services"
        info_rc = parse_legal_info_heuristics(rc_sample)
        self.assertEqual(
            info_rc["adresse_siege"],
            "Étage 2, Avenue des Forces Armées Royales, Rabat",
        )

    def test_dirigeant_with_accents_and_hyphen(self):
        sample = "Dirigeants : ÉRIC EL-ALAMI (CIN AB123456), GÉRANT ; Fatima Benali (C.I.N. BK99999), Associée"
        info = parse_legal_info_heuristics(sample)
        self.assertEqual(info["representant_legal"], "ÉRIC EL-ALAMI (GÉRANT)")
        self.assertEqual(
            info["actionnaires"],
            "ÉRIC EL-ALAMI (GÉRANT) ; Fatima Benali (Associée)",
        )

    def test_forme_juridique_accented(self):
        sample_sarlau = "Forme : SOCIÉTÉ À RESPONSABILITÉ LIMITÉE D'ASSOCIÉ UNIQUE"
        self.assertEqual(parse_legal_info_heuristics(sample_sarlau)["forme_juridique"], "SARL AU")

        sample_sas = "Forme : SOCIÉTÉ PAR ACTIONS SIMPLIFIÉE"
        self.assertEqual(parse_legal_info_heuristics(sample_sas)["forme_juridique"], "SAS")


if __name__ == "__main__":
    unittest.main(verbosity=2)
