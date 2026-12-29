import hashlib
import hmac
import json
import logging
import re
import time
from typing import Dict, Any, Optional
import uuid
import httpx


from app.core.config import settings
from app.services.pdf_service import clean_arabic_text
from app.services.tpme_referentiel import (
    resolve_detailed_branch,
    format_bank_label,
    format_financing_details,
    extract_client_contact,
    normalize_capital_social,
    build_historical_ca_summary,
)

logger = logging.getLogger(__name__)

LEGAL_MAPPING = {
    "sarlau": "SARL AU",
    "sarl": "SARL",
    "sa": "SA",
    "sas": "SAS",
    "snc": "SNC",
    "personne_physique": "Entreprise Individuelle",
}


def sanitize_all_strings(val: Any) -> Any:
    """Nettoie récursivement tous les champs textes pour éliminer strictement tout caractère arabe."""
    if isinstance(val, dict):
        return {k: sanitize_all_strings(v) for k, v in val.items()}
    elif isinstance(val, list):
        return [sanitize_all_strings(v) for v in val]
    elif isinstance(val, str):
        cleaned = clean_arabic_text(val)
        return cleaned
    return val


class WebhookService:
    """Service responsible for consolidating the final investment memorandum JSON and notifying Express."""

    @staticmethod
    def build_consolidated_json(
        pdf_info: Dict[str, Any],
        financial_data: Dict[str, Any],
        narratives: Dict[str, Any],
        stepper_data: Optional[Dict[str, Any]] = None,
        test_data: Optional[Dict[str, Any]] = None,
        client_info: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Formats the unified JSON structure required by Handlebars report generation."""
        stepper_data = stepper_data or {}
        test_data = test_data or {}
        client_info = client_info or {}

        prog_inv = financial_data.get("programme_investissement", {})
        cpc_data = financial_data.get("cpc", {})
        impacts_data = financial_data.get("impacts_socio_economiques", {})
        primes_data = financial_data.get("synthese_primes", {})

        projet_info = financial_data.get("projet", {})
        financement_info = prog_inv.get("financement", {})

        # ---------------------------------------------------------------------
        # 1. Entreprise & Informations Juridiques
        # ---------------------------------------------------------------------
        raw_nom = pdf_info.get("nom")
        if not raw_nom or raw_nom == "Non renseigné":
            raw_nom = client_info.get("nomEntreprise") or test_data.get("nomEntreprise") or "Entreprise Bénéficiaire"

        raw_forme = pdf_info.get("forme_juridique")
        if not raw_forme or raw_forme == "Non renseigné":
            test_forme = str(test_data.get("statutJuridique", "")).lower()
            raw_forme = LEGAL_MAPPING.get(test_forme, "SARL")

        raw_date_crea = pdf_info.get("date_creation")
        if not raw_date_crea or raw_date_crea == "Non renseigné":
            test_annee = test_data.get("anneeCreation")
            if test_annee in ["annee-en-cours", "en-cours-creation"]:
                raw_date_crea = "En cours de création"
            elif test_annee:
                raw_date_crea = str(test_annee)
            else:
                raw_date_crea = "Non renseigné"

        raw_cap = normalize_capital_social(pdf_info.get("capital_social"))

        client_full_name = f"{client_info.get('nom', '')} {client_info.get('prenom', '')}".strip()
        raw_associes = pdf_info.get("actionnaires")
        if not raw_associes or raw_associes == "Non renseigné":
            raw_associes = f"{client_full_name} (Associé Principal)" if client_full_name else "Direction Générale"

        raw_rep = pdf_info.get("representant_legal")
        if not raw_rep or raw_rep == "Non renseigné":
            raw_rep = client_full_name if client_full_name else "Direction Générale"

        rep_telephone, rep_email = extract_client_contact(client_info)

        raw_adresse = pdf_info.get("adresse_siege")
        if not raw_adresse or raw_adresse == "Non renseigné":
            stepper_addr = stepper_data.get("adresse_projet")
            if stepper_addr and stepper_addr != "N/A":
                raw_adresse = stepper_addr
            else:
                raw_adresse = stepper_data.get("province_id") or "Casablanca"

        # Activité & Branche détaillée (synchronisée avec le référentiel TPME)
        resolved_branch = resolve_detailed_branch(
            secteur_code=stepper_data.get("secteur_activite"),
            branche_code=stepper_data.get("branche_activite"),
            test_branche=test_data.get("branche"),
            test_secteur=test_data.get("secteurTravail"),
            pdf_branche=pdf_info.get("branche_activite"),
        )
        human_branche = resolved_branch["detailed_label"]

        raw_act_statutaire = pdf_info.get("activite_statutaire")
        if not raw_act_statutaire or raw_act_statutaire == "Non renseigné":
            raw_act_statutaire = resolved_branch["branch_label"] or "Activités et services industriels"

        raw_act_detaillee = pdf_info.get("activite_detaillee")
        if not raw_act_detaillee or raw_act_detaillee == "Non renseigné":
            raw_act_detaillee = raw_act_statutaire

        # Historique CA dynamique selon la date/année de création réelle (sans exercices antérieurs ni décalage)
        ca_summary = build_historical_ca_summary(
            date_creation=raw_date_crea,
            annee_creation=test_data.get("anneeCreation"),
            test_chiffre_affaires=test_data.get("chiffreAffaires"),
            pdf_info=pdf_info,
        )

        # ---------------------------------------------------------------------
        # 2. Projet d'Investissement
        # ---------------------------------------------------------------------
        # Mode de financement & part d'apport en %
        raw_mode = (
            stepper_data.get("mode_financement")
            or projet_info.get("mode_financement")
            or financement_info.get("mode_financement")
        )
        financing_details = format_financing_details(
            mode_financement=raw_mode,
            part_fonds_propres=stepper_data.get("part_fonds_propres"),
            total_capex=prog_inv.get("total_mad"),
            financement_info=financement_info,
        )
        mode_financement = financing_details["mode_label"]
        part_apport = financing_details["part_apport_label"]
        part_apport_pct = financing_details["part_fonds_propres_pct"]

        # Banque partenaire
        raw_banque = stepper_data.get("banque_partenaire") or projet_info.get("banque_partenaire") or "AWB"
        banque_partenaire = format_bank_label(raw_banque)

        # Lieu de réalisation & Région
        stepper_addr_proj = stepper_data.get("adresse_projet")
        if stepper_addr_proj and stepper_addr_proj != "N/A":
            lieu_realisation = stepper_addr_proj
        else:
            lieu_realisation = stepper_data.get("province_id") or raw_adresse or "Casablanca"

        region = stepper_data.get("region_id") or test_data.get("region") or projet_info.get("region") or "Casablanca-Settat"

        # Coordonnées GPS
        coordonnees_gps = stepper_data.get("gps_coordinates")
        if not coordonnees_gps or coordonnees_gps == "N/A":
            coordonnees_gps = pdf_info.get("coordonnees_gps") if pdf_info.get("coordonnees_gps") != "Non renseigné" else "33.5731° N, 7.5898° W"

        # Information sur le terrain
        regime_foncier = stepper_data.get("regime_foncier")
        titre_foncier = stepper_data.get("titre_foncier")
        if regime_foncier == "ACQUISITION":
            info_terrain = f"Acquisition en pleine propriété (Titre foncier: {titre_foncier})" if titre_foncier else "Acquisition en pleine propriété"
        elif regime_foncier == "LOCATION":
            info_terrain = f"Bail commercial longue durée (Titre: {titre_foncier})" if titre_foncier else "Bail commercial longue durée"
        elif titre_foncier:
            info_terrain = f"{regime_foncier} (Titre: {titre_foncier})"
        else:
            info_terrain = regime_foncier or projet_info.get("info_terrain") or "Bail commercial longue durée"

        # Activité & Biens/Services
        activite_projet = f"Création et modernisation d'unités de production et services spécialisés en {human_branche}"
        biens_services = f"Prestations et solutions techniques spécialisées en {human_branche}"

        from app.services.consultant_service import VirtualConsultantService
        presentation_projet_text = narratives.get("presentation_projet") or ""
        raw_desc = projet_info.get("description") or presentation_projet_text
        description_projet = VirtualConsultantService.sanitize_plain_text(raw_desc)
        if not description_projet or description_projet == "Non renseigné":
            capex_total = prog_inv.get("total_mad")
            capex_mention = (
                f" d'un montant global de {int(round(float(capex_total))):,} MAD".replace(",", " ")
                if isinstance(capex_total, (int, float)) and capex_total > 0
                else ""
            )
            description_projet = (
                f"Projet d'investissement porté par {raw_nom}{capex_mention} dans la branche "
                f"{human_branche}, implanté dans la région {region}."
            )

        final_projet = {
            "description": description_projet,
            "lieu_realisation": lieu_realisation,
            "region": region,
            "coordonnees_gps": coordonnees_gps,
            "info_terrain": info_terrain,
            "branche_activite": human_branche,
            "activite_projet": activite_projet,
            "biens_services": biens_services,
            "mode_financement": mode_financement,
            "part_apport": part_apport,
            "part_apport_pct": part_apport_pct,
            "banque_partenaire": banque_partenaire,
        }

        consolidated = {
            "presentation_generale": {
                "type_dossier": "Projet d'Investissement TPME",
                "cabinet": {
                    "nom_court": "Tamkeen"
                },
                "entreprise": {
                    "nom": raw_nom,
                    "ice": pdf_info.get("ice", "Non renseigné"),
                    "rc": pdf_info.get("rc", "Non renseigné"),
                    "forme_juridique": raw_forme,
                    "activite_statutaire": raw_act_statutaire,
                    "date_creation": raw_date_crea,
                    "branche_activite": human_branche,
                    "activite_detaillee": raw_act_detaillee,
                    "capital_social": str(raw_cap),
                    "actionnaires": raw_associes,
                    "identifiant_fiscal": pdf_info.get("identifiant_fiscal", "Non renseigné"),
                    "cnss": pdf_info.get("cnss", "Non renseigné"),
                    "representant_legal": raw_rep,
                    "representant_telephone": rep_telephone,
                    "representant_email": rep_email,
                    "adresse_siege": raw_adresse,
                    "ca_historique": ca_summary["ca_historique"],
                    "ca_historique_display": ca_summary["display"],
                },
                "projet": final_projet
            },
            "programme_investissement": prog_inv,
            "cpc": cpc_data,
            "impacts_socio_economiques": impacts_data,
            "synthese_primes": primes_data,
            "narrative_report": narratives,
            "argumentaires": narratives
        }

        # Nettoyage anti-arabe absolu sur tous les champs du rapport
        return sanitize_all_strings(consolidated)

    @classmethod
    def send_webhook(cls, dossier_id: int, final_json: Dict[str, Any]) -> bool:
        """Dispatches the consolidated report to Express webhook endpoint with anti-replay headers."""
        webhook_url = settings.EXPRESS_WEBHOOK_URL
        payload = {
            "dossierId": dossier_id,
            "result_json": final_json
        }

        json_body = json.dumps(payload, separators=(',', ':'), ensure_ascii=False)
        timestamp = str(int(time.time()))
        nonce = str(uuid.uuid4())

        headers = {
            "Content-Type": "application/json",
            "X-Webhook-Timestamp": timestamp,
            "X-Webhook-Nonce": nonce,
        }
        secret = settings.INTERNAL_WEBHOOK_SECRET or ""
        if secret:
            headers["X-Internal-Secret"] = secret
            headers["Authorization"] = f"Bearer {secret}"

            # HMAC-SHA256 signature computation over ${timestamp}.${nonce}.${json_body}
            signed_payload = f"{timestamp}.{nonce}.{json_body}"
            signature_hex = hmac.new(
                secret.encode("utf-8"),
                signed_payload.encode("utf-8"),
                hashlib.sha256
            ).hexdigest()
            headers["X-Webhook-Signature"] = f"sha256={signature_hex}"

        try:
            response = httpx.post(
                webhook_url,
                content=json_body.encode("utf-8"),
                headers=headers,
                timeout=settings.WEBHOOK_TIMEOUT_SECONDS
            )
            logger.info(f"[{dossier_id}] Webhook envoyé à {webhook_url}. Code: {response.status_code}")
            return response.status_code in [200, 201, 202, 204]
        except Exception as e:
            logger.error(f"[{dossier_id}] Erreur lors de l'envoi du webhook à {webhook_url}: {e}")
            return False

