"""
Référentiel TPME officiel partagé côté MLOps (Charte de l'Investissement — Loi-cadre n° 03-22).
Synchronisé avec tamkeen/src/components/client/stepper/tpmeReferentiels.ts
et backend_tamkeen_mysql/utils/tpmeReferentiel.js.
"""

import datetime
import json
import re
from typing import Any, Dict, List, Optional, Tuple

SECTEURS_LABELS: Dict[str, str] = {
    "AGRI": "Agriculture, sylviculture et pêche",
    "EXTRAC": "Industries extractives",
    "MANUF": "Industrie manufacturière",
    "ELEC": "Production et distribution d'électricité, de gaz, de vapeur et d'air conditionné",
    "EAU": "Production et distribution d'eau, assainissement, gestion des déchets et dépollution",
    "TRANS": "Transports et entreposage",
    "HOTEL": "Hébergement et restauration",
    "ARTIS": "Artisanat",
    "INFO": "Information et communication",
    "SCIENT": "Activités spécialisées, scientifiques et techniques",
    "EDU": "Enseignement",
    "SANTE": "Santé humaine et action sociale",
    "ARTS": "Arts, spectacles et activités récréatives",
    "AUTRES": "Autres activités de service",
    # Rétrocompatibilité anciens codes
    "IND-AUTO": "Industrie Automobile & Composants",
    "IND-AERO": "Industrie Aéronautique & Spatiale",
    "IND-ELEC": "Industrie Électrique & Électronique",
    "AGRO": "Industrie Agroalimentaire & Transformation",
    "TEXTILE": "Textile, Habillement & Confection",
    "CHIMIE": "Industrie Chimique & Parachimique",
    "PHARMA": "Industrie Pharmaceutique & Médicale",
    "METALLURGIE": "Métallurgie, Mécanique & Électromécanique",
    "ENERGIE": "Énergies Renouvelables & Transition Énergétique",
    "DIGITAL": "Technologies de l'Information & Digitalisation",
    "SERVICES": "Services Industriels & Logistique Spécialisée",
}

BRANCHES_BY_ID: Dict[str, Dict[str, Any]] = {
    "AGRI-1": {"sectorCode": "AGRI", "label": "Aquaculture en mer et en zone littorale", "isPrioritaire": True},
    "AGRI-2": {"sectorCode": "AGRI", "label": "Aquaculture en eau douce", "isPrioritaire": True},
    "AGRI-3": {"sectorCode": "AGRI", "label": "Traitement et valorisation des produits aquacoles", "isPrioritaire": True},
    "EXTRAC-1": {"sectorCode": "EXTRAC", "label": "Extraction de minerais métalliques", "isPrioritaire": False},
    "EXTRAC-2": {"sectorCode": "EXTRAC", "label": "Services de soutien aux industries extractives", "isPrioritaire": False},
    "EXTRAC-3": {"sectorCode": "EXTRAC", "label": "Valorisation et transformation des produits miniers", "isPrioritaire": False},
    "MANUF-1": {"sectorCode": "MANUF", "label": "Industries alimentaires", "isPrioritaire": True},
    "MANUF-2": {"sectorCode": "MANUF", "label": "Fabrication de boissons", "isPrioritaire": True},
    "MANUF-3": {"sectorCode": "MANUF", "label": "Fabrication de textiles", "isPrioritaire": True},
    "MANUF-4": {"sectorCode": "MANUF", "label": "Industrie de l'habillement", "isPrioritaire": True},
    "MANUF-5": {"sectorCode": "MANUF", "label": "Industrie du cuir et de la chaussure", "isPrioritaire": True},
    "MANUF-6": {"sectorCode": "MANUF", "label": "Travail du bois et fabrication d'articles en bois", "isPrioritaire": True},
    "MANUF-7": {"sectorCode": "MANUF", "label": "Industrie du papier et du carton", "isPrioritaire": True},
    "MANUF-8": {"sectorCode": "MANUF", "label": "Imprimerie et reproduction d'enregistrements", "isPrioritaire": True},
    "MANUF-9": {"sectorCode": "MANUF", "label": "Industrie chimique", "isPrioritaire": True},
    "MANUF-10": {"sectorCode": "MANUF", "label": "Industrie pharmaceutique", "isPrioritaire": True},
    "MANUF-11": {"sectorCode": "MANUF", "label": "Fabrication de produits en caoutchouc et en plastique", "isPrioritaire": True},
    "MANUF-12": {"sectorCode": "MANUF", "label": "Fabrication d'autres produits minéraux non métalliques", "isPrioritaire": True},
    "MANUF-13": {"sectorCode": "MANUF", "label": "Métallurgie", "isPrioritaire": True},
    "MANUF-14": {"sectorCode": "MANUF", "label": "Fabrication de produits métalliques", "isPrioritaire": True},
    "MANUF-15": {"sectorCode": "MANUF", "label": "Fabrication de produits informatiques, électroniques et optiques", "isPrioritaire": True},
    "MANUF-16": {"sectorCode": "MANUF", "label": "Fabrication de produits et d'équipements électriques", "isPrioritaire": True},
    "MANUF-17": {"sectorCode": "MANUF", "label": "Fabrication de machines et équipements", "isPrioritaire": True},
    "MANUF-18": {"sectorCode": "MANUF", "label": "Industrie automobile", "isPrioritaire": True},
    "MANUF-19": {"sectorCode": "MANUF", "label": "Fabrication de meubles", "isPrioritaire": True},
    "MANUF-20": {"sectorCode": "MANUF", "label": "Autres industries manufacturières", "isPrioritaire": True},
    "MANUF-21": {"sectorCode": "MANUF", "label": "Industrie des énergies renouvelables", "isPrioritaire": True},
    "ELEC-1": {"sectorCode": "ELEC", "label": "Production d'électricité à base d'énergie renouvelable", "isPrioritaire": False},
    "EAU-1": {"sectorCode": "EAU", "label": "Recyclage, transformation et valorisation des déchets", "isPrioritaire": True},
    "TRANS-1": {"sectorCode": "TRANS", "label": "Entreposage et services auxiliaires des transports", "isPrioritaire": True},
    "HOTEL-1": {"sectorCode": "HOTEL", "label": "Établissements d'hébergement touristique classés", "isPrioritaire": True},
    "HOTEL-2": {"sectorCode": "HOTEL", "label": "Restauration touristique", "isPrioritaire": True},
    "ARTIS-1": {"sectorCode": "ARTIS", "label": "Artisanat de production d'art et utilitaire", "isPrioritaire": True},
    "INFO-1": {"sectorCode": "INFO", "label": "Services de l'information (Outsourcing, IA, Datacenters)", "isPrioritaire": True},
    "EDU-1": {"sectorCode": "EDU", "label": "Formation professionnelle", "isPrioritaire": True},
    "ARTS-1": {"sectorCode": "ARTS", "label": "Activités créatives, artistiques et de spectacle", "isPrioritaire": True},
    "ARTS-2": {"sectorCode": "ARTS", "label": "Activités récréatives et de loisirs", "isPrioritaire": True},
    "SANTE-1": {"sectorCode": "SANTE", "label": "Santé humaine et soins médicaux", "isPrioritaire": True},
    "SCIENT-1": {"sectorCode": "SCIENT", "label": "Activités spécialisées, scientifiques et techniques", "isPrioritaire": False},
    "AUTRES-1": {"sectorCode": "AUTRES", "label": "Autres activités et services aux entreprises", "isPrioritaire": False},
}

BRANCHES_BY_LABEL_LOWER: Dict[str, Dict[str, Any]] = {
    v["label"].lower(): v for v in BRANCHES_BY_ID.values()
}

SECTEUR_TRAVAIL_TO_BRANCHE: Dict[str, str] = {
    "FabricationMeubles": "MANUF-19",
    "IndustrieAutomobile": "MANUF-18",
    "IndustrieAlimentaire": "MANUF-1",
    "IndustrieBoissons": "MANUF-2",
    "IndustrieTextile": "MANUF-3",
    "IndustrieHabillement": "MANUF-4",
    "IndustrieCuirChaussure": "MANUF-5",
    "MenuiserieBois": "MANUF-6",
    "PapierCarton": "MANUF-7",
    "ImpressionReproduction": "MANUF-8",
    "IndustrieChimique": "MANUF-9",
    "IndustriePharmaceutique": "MANUF-10",
    "DispositifsMedicaux": "MANUF-10",
    "CaoutchoucPlastique": "MANUF-11",
    "ProduitsNonMetalliques": "MANUF-12",
    "ProduitsMetalliques": "MANUF-14",
    "EquipementsElectroniques": "MANUF-15",
    "MaterielsElectriques": "MANUF-16",
    "MachinesNonClassés": "MANUF-17",
    "AutresTransports": "MANUF-18",
    "IndustriesTransformation": "MANUF-20",
    "AutresIndustriesTransformation": "MANUF-20",
    "ReparationMachines": "MANUF-20",
    "EnergiesRenouvelables": "MANUF-21",
    "ElectriciteRenouvelable": "MANUF-21",
    "EconomieRurale": "AGRI-1",
    "ExploitationForestiere": "AGRI-1",
    "PecheMaritime": "AGRI-1",
    "PecheCotiere": "AGRI-1",
    "AquacultureMarine": "AGRI-1",
    "AquacultureEauDouce": "AGRI-2",
    "ValorisationProduitsAquatiques": "AGRI-3",
    "IndustriesExtractives": "EXTRAC-1",
    "ExtractionMinerais": "EXTRAC-1",
    "SoutienExtractives": "EXTRAC-2",
    "ValorisationMineraux": "EXTRAC-3",
    "EnergieElectriciteGaz": "ELEC-1",
    "EfficaciteEnergetique": "ELEC-1",
    "EauAssainissementDechets": "EAU-1",
    "DechetsDangereux": "EAU-1",
    "DechetsNonDangereux": "EAU-1",
    "Depollution": "EAU-1",
    "TransportLogistique": "TRANS-1",
    "StockageTransport": "TRANS-1",
    "ServicesPostaux": "TRANS-1",
    "HebergementRestauration": "HOTEL-1",
    "HebergementTouristique": "HOTEL-1",
    "RestaurantsTouristiques": "HOTEL-2",
    "ActiviteTouristique": "HOTEL-1",
    "Artisanat": "ARTIS-1",
    "Informatique": "INFO-1",
    "SolutionsDigitalesNTIC": "INFO-1",
    "ServicesInfo": "INFO-1",
    "Telecom": "INFO-1",
    "ProductionAudiovisuelle": "INFO-1",
    "MediasCommunication": "INFO-1",
    "Diffusion": "INFO-1",
    "ActivitesScientifiquesTechniques": "SCIENT-1",
    "RechercheInnovation": "SCIENT-1",
    "ControleTechnique": "SCIENT-1",
    "ServicesTechniquesIndustrie": "SCIENT-1",
    "SoutienIndustriel": "SCIENT-1",
    "Education": "EDU-1",
    "FormationPro": "EDU-1",
    "SanteActionSociale": "SANTE-1",
    "Sante": "SANTE-1",
    "ArtsDivertissementSpectacles": "ARTS-1",
    "ActivitesArtCulture": "ARTS-1",
    "IndustriesCreativesCulturelles": "ARTS-1",
    "CreationArtistique": "ARTS-1",
    "ActivitesRecreatives": "ARTS-2",
    "ActivitesSport": "ARTS-2",
    "AutresServices": "AUTRES-1",
    "ServicesPersonnes": "AUTRES-1",
    "ServicesEntreprises": "AUTRES-1",
    "CommerceTraditionnelEcommerce": "AUTRES-1",
}

BANK_LABELS: Dict[str, str] = {
    "AWB": "Attijariwafa Bank",
    "BP": "Banque Populaire (BCP)",
    "BCP": "Banque Populaire (BCP)",
    "BOA": "Bank of Africa (BMCE Group)",
    "BMCE": "Bank of Africa (BMCE Group)",
    "CDM": "Crédit du Maroc",
    "SG": "Société Générale Maroc",
    "SGMB": "Société Générale Maroc",
    "CIH": "CIH Bank",
    "BMCI": "BMCI (Groupe BNP Paribas)",
    "CAM": "Crédit Agricole du Maroc",
    "CFG": "CFG Bank",
    "ALBARID": "Al Barid Bank",
    "AL-BARID": "Al Barid Bank",
    "AUTRE": "Autre établissement / Financement propre exclusif",
}


def _is_blank(val: Any) -> bool:
    if val is None:
        return True
    s = str(val).strip()
    return not s or s.lower() in ("non renseigné", "n/a")


def _find_branch(code_or_label: Any) -> Optional[Dict[str, Any]]:
    if _is_blank(code_or_label):
        return None
    trimmed = str(code_or_label).strip()
    if trimmed in BRANCHES_BY_ID:
        return BRANCHES_BY_ID[trimmed]
    if trimmed.upper() in BRANCHES_BY_ID:
        return BRANCHES_BY_ID[trimmed.upper()]
    if trimmed.lower() in BRANCHES_BY_LABEL_LOWER:
        return BRANCHES_BY_LABEL_LOWER[trimmed.lower()]
    return None


def resolve_detailed_branch(
    secteur_code: Optional[str] = None,
    branche_code: Optional[str] = None,
    test_branche: Optional[str] = None,
    test_secteur: Optional[str] = None,
    pdf_branche: Optional[str] = None,
) -> Dict[str, Any]:
    """Résout le libellé lisible du secteur et de la branche détaillée."""
    matched_branch = _find_branch(branche_code)
    branch_label = matched_branch["label"] if matched_branch else None

    if not branch_label and not _is_blank(branche_code):
        candidate = str(branche_code).strip()
        if candidate not in SECTEURS_LABELS:
            branch_label = candidate

    if not branch_label and not _is_blank(test_branche):
        from_test = _find_branch(test_branche)
        if from_test:
            matched_branch = from_test
            branch_label = from_test["label"]
        else:
            branch_label = str(test_branche).strip()

    if not branch_label and not _is_blank(test_secteur):
        mapped_id = SECTEUR_TRAVAIL_TO_BRANCHE.get(str(test_secteur).strip())
        if mapped_id and mapped_id in BRANCHES_BY_ID:
            matched_branch = BRANCHES_BY_ID[mapped_id]
            branch_label = matched_branch["label"]
        elif str(test_secteur).strip() in SECTEURS_LABELS:
            branch_label = SECTEURS_LABELS[str(test_secteur).strip()]

    effective_sector_code = (
        str(secteur_code).strip()
        if not _is_blank(secteur_code)
        else (matched_branch["sectorCode"] if matched_branch else None)
    )

    sector_label = None
    if effective_sector_code:
        sector_label = SECTEURS_LABELS.get(effective_sector_code) or SECTEURS_LABELS.get(
            effective_sector_code.upper()
        )

    if not branch_label and sector_label:
        branch_label = sector_label

    if not branch_label and not _is_blank(pdf_branche):
        branch_label = str(pdf_branche).strip()

    if not branch_label:
        branch_label = "Industrie & Services"

    detailed_label = branch_label
    if (
        sector_label
        and sector_label.lower() != branch_label.lower()
        and sector_label.lower() not in branch_label.lower()
    ):
        detailed_label = f"{sector_label} — {branch_label}"

    return {
        "sector_code": effective_sector_code,
        "sector_label": sector_label or branch_label,
        "branch_label": branch_label,
        "detailed_label": detailed_label,
    }


def format_bank_label(raw_bank: Any) -> str:
    if _is_blank(raw_bank):
        return "Attijariwafa Bank"
    key = str(raw_bank).strip()
    return BANK_LABELS.get(key) or BANK_LABELS.get(key.upper()) or key


def format_financing_details(
    mode_financement: Any = None,
    part_fonds_propres: Any = None,
    total_capex: Any = None,
    financement_info: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Formate le mode de financement et la part d'apport en % (et montant MAD si disponible)."""
    financement_info = financement_info or {}
    raw_mode = str(mode_financement or financement_info.get("mode_financement") or "").strip()
    upper_mode = raw_mode.upper()

    raw_fp = part_fonds_propres if part_fonds_propres is not None else financement_info.get("part_fonds_propres")
    fp_pct: Optional[float] = None
    if raw_fp is not None and raw_fp != "":
        try:
            fp_pct = float(raw_fp)
        except (TypeError, ValueError):
            fp_pct = None

    if upper_mode == "100_FONDS_PROPRES":
        fp_pct = 100.0
    elif fp_pct is None or fp_pct < 0 or fp_pct > 100:
        fp_pct = 30.0 if upper_mode in ("MIXTE", "DETTE_ET_FP") else 100.0

    fp_val = int(fp_pct) if fp_pct == int(fp_pct) else round(fp_pct, 2)
    dette_pct = round(100.0 - fp_pct, 2)
    dette_val = int(dette_pct) if dette_pct == int(dette_pct) else dette_pct

    if upper_mode == "100_FONDS_PROPRES" or (dette_pct == 0 and (not raw_mode or upper_mode == "MIXTE")):
        mode_label = "100% Fonds Propres"
    elif upper_mode in ("MIXTE", "DETTE_ET_FP"):
        mode_label = f"Mixte : Fonds propres ({fp_val}%) / Crédit bancaire ({dette_val}%)"
    elif raw_mode and "%" in raw_mode:
        mode_label = raw_mode
    elif raw_mode:
        mode_label = f"{raw_mode.replace('_', ' ')} (Fonds propres : {fp_val}% / Crédit : {dette_val}%)"
    else:
        mode_label = (
            f"Mixte : Fonds propres ({fp_val}%) / Crédit bancaire ({dette_val}%)"
            if dette_pct > 0
            else "100% Fonds Propres"
        )

    apport_amount = None
    raw_apport = financement_info.get("apport_mad")
    if raw_apport is not None:
        try:
            val = float(raw_apport)
            if val > 0:
                apport_amount = val
        except (TypeError, ValueError):
            pass

    if apport_amount is None and total_capex is not None:
        try:
            cap = float(total_capex)
            if cap > 0:
                apport_amount = (cap * fp_pct) / 100.0
        except (TypeError, ValueError):
            pass

    if apport_amount is not None:
        apport_fmt = f"{int(round(apport_amount)):,}".replace(",", " ")
        part_apport_label = f"{fp_val}% ({apport_fmt} MAD)"
    else:
        part_apport_label = f"{fp_val}%"

    return {
        "mode_label": mode_label,
        "part_fonds_propres_pct": fp_val,
        "part_dette_pct": dette_val,
        "part_apport_label": part_apport_label,
    }


def extract_client_contact(client_info: Optional[Dict[str, Any]]) -> Tuple[Optional[str], Optional[str]]:
    """Extrait (telephone, email) propres depuis client_info."""
    if not client_info or not isinstance(client_info, dict):
        return None, None

    raw_phones = client_info.get("telephones")
    if isinstance(raw_phones, str):
        try:
            raw_phones = json.loads(raw_phones)
        except Exception:
            raw_phones = [p.strip() for p in raw_phones.replace(";", ",").split(",")]

    telephone = None
    if isinstance(raw_phones, list):
        valid = [str(p).strip() for p in raw_phones if p is not None and len(str(p).strip()) >= 6]
        if valid:
            telephone = " / ".join(valid)
    elif isinstance(client_info.get("telephone"), str) and len(client_info["telephone"].strip()) >= 6:
        telephone = client_info["telephone"].strip()

    raw_email = client_info.get("email")
    email = str(raw_email).strip() if isinstance(raw_email, str) and "@" in raw_email else None

    return telephone, email


def normalize_capital_social(raw_cap: Any) -> str:
    """Supprime les suffixes monétaires redondants (MAD/DH) et formate proprement le capital social."""
    if _is_blank(raw_cap) or str(raw_cap).strip() == "0":
        return "100 000"

    cleaned = re.sub(r"\b(?:MAD|DHS?|DIRHAMS?)\b", "", str(raw_cap), flags=re.IGNORECASE)
    cleaned = cleaned.replace("\u202f", " ").replace("\u00a0", " ")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if not cleaned:
        return "100 000"

    numeric_candidate = cleaned.replace(" ", "").replace(",", ".")
    if re.match(r"^\d+(?:\.\d+)?$", numeric_candidate):
        val = float(numeric_candidate)
        if val > 0:
            if val == int(val):
                return f"{int(val):,}".replace(",", " ")
            return f"{val:,.2f}".replace(",", " ").replace(".", ",")

    return cleaned


def extract_creation_year(
    date_creation: Any = None,
    annee_creation: Any = None,
    reference_year: Optional[int] = None,
) -> Tuple[Optional[int], bool]:
    """Extrait l'année de création réelle (depuis date_creation du RC ou anneeCreation du test)."""
    ref_year = reference_year or datetime.datetime.now().year
    raw_date = "" if date_creation is None else str(date_creation).strip()
    raw_annee = "" if annee_creation is None else str(annee_creation).strip()

    date_match = re.search(r"\b((?:19|20)\d{2})\b", raw_date)
    if date_match:
        yr = int(date_match.group(1))
        return yr, yr >= ref_year

    lower_date = raw_date.lower()
    lower_annee = raw_annee.lower()
    if (
        lower_annee in ("annee-en-cours", "en-cours-creation")
        or "en cours" in lower_date
    ):
        return ref_year, True

    if lower_annee.startswith("avant-"):
        m = re.search(r"((?:19|20)\d{2})", lower_annee)
        bound = (int(m.group(1)) - 1) if m else (ref_year - 4)
        return bound, False

    annee_match = re.search(r"\b((?:19|20)\d{2})\b", raw_annee)
    if annee_match:
        yr = int(annee_match.group(1))
        return yr, yr >= ref_year

    return None, False


def _parse_ca_numeric(raw: Any) -> Optional[float]:
    if raw is None or raw == "":
        return None
    if isinstance(raw, (int, float)):
        return float(raw) if raw >= 0 else None
    s = str(raw).strip()
    if not s or s.lower() in ("non renseigné", "n/a"):
        return None
    cleaned = re.sub(r"\b(?:MAD|DHS?|DIRHAMS?)\b", "", s, flags=re.IGNORECASE)
    cleaned = re.sub(r"[\u202f\u00a0\s]+", "", cleaned).replace(",", ".")
    if not re.match(r"^\d+(?:\.\d+)?$", cleaned):
        return None
    val = float(cleaned)
    return val if val >= 0 else None


def _format_ca_amount(val: float) -> str:
    if val == int(val):
        return f"{int(val):,}".replace(",", " ")
    return f"{val:,.2f}".replace(",", " ").replace(".", ",")


def build_historical_ca_summary(
    date_creation: Any = None,
    annee_creation: Any = None,
    test_chiffre_affaires: Any = None,
    pdf_info: Optional[Dict[str, Any]] = None,
    reference_year: Optional[int] = None,
) -> Dict[str, Any]:
    """Construit un historique de CA cohérent avec l'année de création (sans années antérieures ni décalage)."""
    ref_year = reference_year or datetime.datetime.now().year
    creation_year, is_in_creation = extract_creation_year(
        date_creation=date_creation,
        annee_creation=annee_creation,
        reference_year=ref_year,
    )

    test_ca = test_chiffre_affaires
    if isinstance(test_ca, str):
        try:
            test_ca = json.loads(test_ca)
        except Exception:
            test_ca = {}
    if not isinstance(test_ca, dict):
        test_ca = {}

    pdf_dict = pdf_info if isinstance(pdf_info, dict) else {}

    def read_year_value(yr: int) -> Optional[float]:
        test_val = _parse_ca_numeric(test_ca.get(f"chiffreAffaire{yr}"))
        if test_val is not None:
            return test_val
        return _parse_ca_numeric(pdf_dict.get(f"ca_{yr}"))

    clean_historique: Dict[str, str] = {}

    if is_in_creation or (creation_year is not None and creation_year >= ref_year):
        cur_val = read_year_value(ref_year)
        if cur_val is not None and cur_val > 0:
            fmt = _format_ca_amount(cur_val)
            clean_historique[f"ca_{ref_year}"] = fmt
            return {
                "creation_year": creation_year,
                "is_new_company": True,
                "years": [ref_year],
                "ca_historique": clean_historique,
                "display": f"Entreprise nouvellement créée — {ref_year} (en cours / prévisionnel) : {fmt} MAD",
            }
        return {
            "creation_year": creation_year,
            "is_new_company": True,
            "years": [],
            "ca_historique": clean_historique,
            "display": "Entreprise nouvellement créée — aucun exercice antérieur clôturé",
        }

    candidates = [ref_year - 3, ref_year - 2, ref_year - 1]
    closed_years: List[int] = (
        [y for y in candidates if y >= creation_year]
        if creation_year is not None
        else candidates
    )

    parts: List[str] = []
    for yr in closed_years:
        val = read_year_value(yr)
        if val is not None:
            fmt = _format_ca_amount(val)
            clean_historique[f"ca_{yr}"] = fmt
            parts.append(f"{yr} : {fmt} MAD")
        else:
            clean_historique[f"ca_{yr}"] = "Non renseigné"
            parts.append(f"{yr} : Non renseigné")

    cur_val = read_year_value(ref_year)
    if cur_val is not None and cur_val > 0:
        fmt = _format_ca_amount(cur_val)
        clean_historique[f"ca_{ref_year}"] = fmt
        parts.append(f"{ref_year} (en cours) : {fmt} MAD")

    return {
        "creation_year": creation_year,
        "is_new_company": False,
        "years": closed_years,
        "ca_historique": clean_historique,
        "display": (
            " | ".join(parts)
            if parts
            else "Entreprise nouvellement créée — aucun exercice antérieur clôturé"
        ),
    }
