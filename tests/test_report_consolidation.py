import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.services.consultant_service import VirtualConsultantService
from app.services.tpme_referentiel import (
    resolve_detailed_branch,
    format_financing_details,
    format_bank_label,
    extract_client_contact,
    normalize_capital_social,
    build_historical_ca_summary,
)
from app.services.webhook_service import WebhookService


class TestReportConsolidation12b(unittest.TestCase):
    def test_resolve_detailed_branch_uses_stepper_codes(self):
        res_hotel = resolve_detailed_branch(secteur_code="HOTEL", branche_code="HOTEL-1")
        self.assertEqual(
            res_hotel["detailed_label"],
            "Hébergement et restauration — Établissements d'hébergement touristique classés",
        )

        res_manuf = resolve_detailed_branch(secteur_code="MANUF", branche_code="MANUF-19")
        self.assertEqual(
            res_manuf["detailed_label"],
            "Industrie manufacturière — Fabrication de meubles",
        )

        res_test_only = resolve_detailed_branch(test_secteur="TransportLogistique")
        self.assertEqual(
            res_test_only["detailed_label"],
            "Transports et entreposage — Entreposage et services auxiliaires des transports",
        )

    def test_format_financing_details_handles_mixte_and_100_fp(self):
        mixte = format_financing_details(
            mode_financement="MIXTE",
            part_fonds_propres=30,
            total_capex=3000000,
        )
        self.assertEqual(mixte["mode_label"], "Mixte : Fonds propres (30%) / Crédit bancaire (70%)")
        self.assertEqual(mixte["part_apport_label"], "30% (900 000 MAD)")
        self.assertEqual(mixte["part_fonds_propres_pct"], 30)

        full_fp = format_financing_details(
            mode_financement="100_FONDS_PROPRES",
            part_fonds_propres=100,
            total_capex=2000000,
        )
        self.assertEqual(full_fp["mode_label"], "100% Fonds Propres")
        self.assertEqual(full_fp["part_apport_label"], "100% (2 000 000 MAD)")

    def test_sanitize_plain_text_preserves_narrative_citing_loi_cadre(self):
        narratives = VirtualConsultantService.generate_expert_deterministic_narrative(
            company_name="Riad Atlas SARL",
            forme_juridique="SARL",
            secteur="Hébergement et restauration — Établissements d'hébergement touristique classés",
            total_capex=3000000,
            part_fp=30,
            part_dette=70,
            taux_terri=10,
            zone="ZONE_A",
            bonus_eco=10,
            taux_global=25,
            subvention_estimee=750000,
            ca_croisiere=4000,
            emplois_directs=12,
            emplois_indirects=0,
            region="Marrakech-Safi",
        )
        sanitized = VirtualConsultantService.sanitize_plain_text(narratives["presentation_projet"])
        self.assertTrue(len(sanitized) > 100, "Le paragraphe de présentation ne doit jamais être supprimé")
        self.assertIn("Riad Atlas SARL", sanitized)
        self.assertIn("Loi-cadre n° 03-22", sanitized)

        # Les lignes courtes d'en-tête parasite restent bien supprimées
        with_banner = "DOSSIER D'ARGUMENTATION\nCadre de référence : Loi-cadre n° 03-22\n" + narratives["presentation_projet"]
        sanitized_banner = VirtualConsultantService.sanitize_plain_text(with_banner)
        self.assertNotIn("DOSSIER D'ARGUMENTATION", sanitized_banner)
        self.assertNotIn("Cadre de référence :", sanitized_banner)
        self.assertIn("Riad Atlas SARL", sanitized_banner)

    def test_build_consolidated_json_full_12b_fields(self):
        pdf_info = {
            "nom": "Riad Atlas SARL",
            "forme_juridique": "SARL",
            "ice": "001234567890001",
            "rc": "45892",
            "identifiant_fiscal": "40123456",
            "cnss": "7654321",
            "representant_legal": "Karim Bennani (Gérant)",
            "activite_statutaire": "Hôtel et restauration touristique",
            "activite_detaillee": "Hôtel et restauration touristique",
        }
        stepper_data = {
            "secteur_activite": "HOTEL",
            "branche_activite": "HOTEL-1",
            "mode_financement": "MIXTE",
            "part_fonds_propres": 35,
            "banque_partenaire": "BCP",
            "region_id": "Marrakech-Safi",
            "province_id": "Marrakech",
            "adresse_projet": "Avenue Mohammed VI, Marrakech",
        }
        financial_data = {
            "programme_investissement": {
                "total_mad": 4000000,
                "financement": {
                    "mode_financement": "MIXTE",
                    "part_fonds_propres": 35,
                    "part_dette": 65,
                    "apport_mad": 1400000,
                },
            },
            "cpc": {},
            "impacts_socio_economiques": {"emplois_directs": 12},
            "synthese_primes": {},
        }
        client_info = {
            "nom": "Bennani",
            "prenom": "Karim",
            "email": "karim@riadatlas.ma",
            "telephones": ["0661223344"],
        }
        narratives = VirtualConsultantService.generate_narratives(
            pdf_info=pdf_info,
            financial_data=financial_data,
            stepper_data=stepper_data,
            client_info=client_info,
        )

        consolidated = WebhookService.build_consolidated_json(
            pdf_info=pdf_info,
            financial_data=financial_data,
            narratives=narratives,
            stepper_data=stepper_data,
            client_info=client_info,
        )

        ent = consolidated["presentation_generale"]["entreprise"]
        proj = consolidated["presentation_generale"]["projet"]

        self.assertEqual(
            ent["branche_activite"],
            "Hébergement et restauration — Établissements d'hébergement touristique classés",
        )
        self.assertEqual(proj["branche_activite"], ent["branche_activite"])
        self.assertEqual(ent["representant_telephone"], "0661223344")
        self.assertEqual(ent["representant_email"], "karim@riadatlas.ma")
        self.assertEqual(proj["mode_financement"], "Mixte : Fonds propres (35%) / Crédit bancaire (65%)")
        self.assertEqual(proj["part_apport"], "35% (1 400 000 MAD)")
        self.assertEqual(proj["banque_partenaire"], "Banque Populaire (BCP)")
        self.assertNotEqual(proj["description"], "Non renseigné")
        self.assertIn("Riad Atlas SARL", proj["description"])

    def test_bank_and_contact_helpers(self):
        self.assertEqual(format_bank_label("SGMB"), "Société Générale Maroc")
        self.assertEqual(format_bank_label("AL-BARID"), "Al Barid Bank")
        phone, email = extract_client_contact({"telephones": '["0611223344"]', "email": "test@ex.ma"})
        self.assertEqual(phone, "0611223344")
        self.assertEqual(email, "test@ex.ma")
        self.assertEqual(normalize_capital_social("100 000,00 MAD"), "100 000")
        self.assertEqual(normalize_capital_social("500000 DH"), "500 000")

    def test_build_historical_ca_summary_newly_created_and_2025(self):
        # Société créée en 2025 -> ne garde que 2025 (pas 2023/2024)
        res_2025 = build_historical_ca_summary(
            date_creation="29/07/2025",
            test_chiffre_affaires={"chiffreAffaire2024": 44444, "chiffreAffaire2025": 34444},
            reference_year=2026,
        )
        self.assertEqual(res_2025["display"], "2025 : 34 444 MAD")
        self.assertNotIn("ca_2023", res_2025["ca_historique"])
        self.assertNotIn("ca_2024", res_2025["ca_historique"])

        # Société en cours de création -> mention dédiée sans 2023/2024/2025
        res_new = build_historical_ca_summary(
            date_creation="En cours de création",
            annee_creation="en-cours-creation",
            test_chiffre_affaires={"chiffreAffaire2026": 0},
            reference_year=2026,
        )
        self.assertEqual(
            res_new["display"],
            "Entreprise nouvellement créée — aucun exercice antérieur clôturé",
        )

        # Société créée en 2024 -> 2024 & 2025 uniquement, sans décalage
        res_2024 = build_historical_ca_summary(
            date_creation="12/05/2024",
            test_chiffre_affaires={"chiffreAffaire2024": 600000},
            reference_year=2026,
        )
        self.assertEqual(res_2024["display"], "2024 : 600 000 MAD | 2025 : Non renseigné")

    def test_narrative_does_not_invent_indirect_jobs_when_zero(self):
        narr_zero = VirtualConsultantService.generate_expert_deterministic_narrative(
            company_name="Atlas SARL",
            forme_juridique="SARL",
            secteur="Industrie manufacturière — Fabrication de meubles",
            total_capex=2000000,
            part_fp=100,
            part_dette=0,
            taux_terri=10,
            zone="ZONE_A",
            bonus_eco=10,
            taux_global=20,
            subvention_estimee=400000,
            ca_croisiere=3000,
            emplois_directs=8,
            emplois_indirects=0,
            region="Casablanca-Settat",
        )
        impact_text = narr_zero["impact_socio_economique_argumentaire"]
        self.assertIn("8 emplois directs", impact_text)
        self.assertNotIn("0 emplois indirects", impact_text)
        self.assertNotIn("16 emplois indirects", impact_text)

        narr_with_ind = VirtualConsultantService.generate_expert_deterministic_narrative(
            company_name="Atlas SARL",
            forme_juridique="SARL",
            secteur="Industrie manufacturière — Fabrication de meubles",
            total_capex=2000000,
            part_fp=100,
            part_dette=0,
            taux_terri=10,
            zone="ZONE_A",
            bonus_eco=10,
            taux_global=20,
            subvention_estimee=400000,
            ca_croisiere=3000,
            emplois_directs=8,
            emplois_indirects=5,
            region="Casablanca-Settat",
        )
        self.assertIn("5 emplois indirects", narr_with_ind["impact_socio_economique_argumentaire"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
