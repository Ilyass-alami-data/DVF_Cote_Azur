import json
import time
import requests
import os 
from datetime import datetime, timezone

RESOURCE_ID = "4fa87df4-ac08-447f-8460-2daed16c2cfb"
BASE_URL = f"https://tabular-api.data.gouv.fr/api/resources/{RESOURCE_ID}/data/"
DEPARTEMENTS_CIBLES = ["06", "83"]
MILLESIME = "2026-S1"

DOSSIER = os.path.dirname(os.path.abspath(__file__))

FICHIER_SORTIE = "raw_dvf.jsonl"
FICHIER_ETAT = "extract_state.json"
FICHIER_MANIFEST = "manifest.json"

CODES_TEMPORAIRES = (429, 500, 502, 503, 504)
EN_TETES = {
    "User-Agent": "PortfolioDataEngineering-DVFCoteAzur/2.0"
}

def ajouter_jsonl(lignes, nom_fichier=FICHIER_SORTIE):
    """Ajoute chaque ligne en Json lines à la fin du fichier (sans tout réécrire)."""
    with open(nom_fichier, "a", encoding="utf-8") as f:
        for ligne in lignes:
            f.write(json.dumps(ligne, ensure_ascii=False) + "\n")

def charger_etat():
    """Charge la position de reprise si une extraction précédente a été interrompu."""
    if os.path.exists(FICHIER_ETAT):
        with open(FICHIER_ETAT, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}

def sauvegarder_etat(etat):
    """Mémorise l'URL next et les compteurs après chaque page validée."""
    with open(FICHIER_ETAT, "w", encoding="utf-8") as f:
        json.dump(etat, f, ensure_ascii=False, indent=2)


def appeler_api_avec_retry(session, url, params=None, max_tentatives=5):
    """Réessaie uniquement sur les erreurs temporaires (429, 5xx) et échoue vite sinon."""
    for tentative in range(1, max_tentatives + 1):
        try:
            reponse = session.get(url, params=params, timeout=45)


            if reponse.status_code == 200:
                return reponse.json()

            if reponse.status_code not in CODES_TEMPORAIRES:
                reponse.raise_for_status()

            pause = 2 * tentative    
            print(f"   ⚠️ Serveur occupé (Code {reponse.status_code}), essai {tentative}/{max_tentatives} dans {pause}s...")
            time.sleep(pause)

        except requests.exceptions.RequestException as err:
            pause = 2 * tentative
            print(f"   ⚠️ Erreur réseau ({type(err).__name__}), essai {tentative}/{max_tentatives} dans {pause}s...")
            time.sleep(pause)

    print("   ⚠️ Page ignorée après 5 tentatives : reprise possible au prochain lancement.")
    return None


# Dev/demo cap: the __main__ entry point currently calls this with max_pages=3
# (page_size=50). Raise the cap or pass max_pages=None for a full historical extract.
def extraire_departement(session, code_dept, etat, page_size=25, max_pages=6):
    """Extrait les pages d'un département avec reprise sur incident et contrôle qualité."""
    etat_dept = etat.get(code_dept, {})

    if etat_dept.get("termine"):
        print(f"⏭️ Département {code_dept} déjà extrait complètement ({etat_dept.get('nb_recues', 0)} lignes).")
        return etat_dept

    url = etat_dept.get("next_url", BASE_URL)
    est_premiere_requete = "next_url" not in etat_dept
    params = {"code_departement__exact": code_dept, "page_size": page_size} if est_premiere_requete else None

    nb_recues = etat_dept.get("nb_recues", 0)
    total_api = etat_dept.get("total_api")
    pages_session = 0
    date_extraction = datetime.now(timezone.utc).isoformat()

    while url:
        pages_session += 1
        payload = appeler_api_avec_retry(session, url, params=params)
        params = None  # Les pages suivantes utilisent directement links["next"]

        if payload is None:
            break

        if total_api is None:
            total_api = payload.get("meta", {}).get("total", 0)
            print(f"📡 Département {code_dept} : {total_api:,} lignes brutes disponibles sur l'API.")

        batch = payload.get("data", [])

        # Garde-fou : vérifier que le filtre département survit à la pagination
        if batch:
            departements_recus = {l.get("code_departement") for l in batch}
            if departements_recus != {code_dept}:
                raise ValueError(f"Arrêt sécurité : départements inattendus reçus {departements_recus}")

        # Ajout des métadonnées de lignage (lineage) sur chaque ligne brute
        for ligne in batch:
            ligne["_millesime"] = MILLESIME
            ligne["_extracted_at"] = date_extraction

        ajouter_jsonl(batch)
        nb_recues += len(batch)
        next_url = payload.get("links", {}).get("next")
        termine = next_url is None

        # Mise à jour immédiate du point de reprise
        etat[code_dept] = {
            "next_url": next_url,
            "nb_recues": nb_recues,
            "total_api": total_api,
            "termine": termine,
        }
        sauvegarder_etat(etat)

        print(f"   -> Lot ajouté dans {FICHIER_SORTIE} ({nb_recues}/{total_api:,} lignes pour le {code_dept})")

        if max_pages is not None and pages_session >= max_pages:
            break

        url = next_url
        time.sleep(0.5)

    return etat.get(code_dept, {})


if __name__ == "__main__":
    etat_global = charger_etat()
    tout_complet = True

    with requests.Session() as session:
        session.headers.update(EN_TETES)

        for dept in DEPARTEMENTS_CIBLES:
            # Development cap: 3 pages x 50 rows per department. Pass max_pages=None for a full extract.
            bilan_dept = extraire_departement(session, dept, etat_global, page_size=50, max_pages=3)
            nb_recues = bilan_dept.get("nb_recues", 0)
            total_api = bilan_dept.get("total_api", 0)

            if not bilan_dept.get("termine"):
                tout_complet = False
                print(f"⚠️ Département {dept} PARTIEL : {nb_recues:,}/{total_api:,} lignes (mode test max_pages ou coupure API).")
            elif nb_recues != total_api:
                tout_complet = False
                print(f"⚠️ Département {dept} INCOMPLET : {nb_recues:,} lignes reçues vs {total_api:,} annoncées.")

    # Écriture du fichier manifest.json pour tracer le lot extrait
    manifest = {
        "millesime": MILLESIME,
        "date_execution_utc": datetime.now(timezone.utc).isoformat(),
        "fichier_donnees": FICHIER_SORTIE,
        "statut_global": "COMPLET" if tout_complet else "PARTIEL",
        "details_departements": etat_global,
    }
    with open(FICHIER_MANIFEST, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    print("-" * 60)
    if tout_complet:
        print(f"✅ Extraction 100 % COMPLÈTE sauvegardée dans {FICHIER_SORTIE}.")
    else:
        print(f"ℹ️ Extraction PARTIELLE enregistrée dans {FICHIER_SORTIE} (voir {FICHIER_MANIFEST}).")
   