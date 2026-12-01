import json
import os
from datetime import datetime, timezone
import hashlib
import sqlite3

DOSSIER = os.path.dirname(os.path.abspath(__file__))

# ==============================================================================
# ÉTAPE 1 : LECTURE DU FICHIER BRUT JSONL & REGROUPEMENT PAR id_mutation
# ==============================================================================
with open(os.path.join(DOSSIER, "raw_dvf.jsonl"), "r", encoding="utf-8") as fichier:
    lignes_brutes = [json.loads(ligne) for ligne in fichier if ligne.strip()]

mutations = {}
for ligne in lignes_brutes:
    id_mut = ligne.get("id_mutation")
    if id_mut not in mutations:
        mutations[id_mut] = []
    mutations[id_mut].append(ligne)

# ==============================================================================
# ÉTAPE 2 : POSTE DE DOUANE (DATA QUALITY & QUARANTAINE)
# ==============================================================================
ventes_valides = []
rejets_quarantaine = []

for id_mut, liste_lignes in mutations.items():
    logements = []
    nb_dependances = 0
    surface_terrain_totale = 0.0

    for l in liste_lignes:
        type_bien = l.get("type_local")

        # 1. Si type_bien vaut "Maison" ou "Appartement", ajouter la ligne 'l' dans la liste 'logements'
        # Indice : if type_bien in ("Maison", "Appartement"):
        
        if type_bien in  ("Maison", "Appartement"):
           logements.append(l)
           

        if type_bien == "Dépendance":
            nb_dependances += 1

        if l.get("surface_terrain"):
            surface_terrain_totale += float(l["surface_terrain"])

    # --- BARRIÈRE 1 : Nombre de logements ---
    # 2. Vérifier si la liste 'logements' est vide (len(logements) == 0)
    if len(logements) == 0:  # À COMPLÉTER
        rejets_quarantaine.append({
            "id_mutation": id_mut,
            "motif": "AUCUN_LOGEMENT_HABITABLE",
            "lignes": liste_lignes,
        })
        continue

    if len(logements) > 1:
        rejets_quarantaine.append({
            "id_mutation": id_mut,
            "motif": "VENTE_MULTI_BIENS",
            "lignes": liste_lignes,
        })
        continue

    # Ici, il y a exactement 1 logement principal
    bien = logements[0]
    prix = bien.get("valeur_fonciere")
    surface = bien.get("surface_reelle_bati")

    # --- BARRIÈRE 2 : Prix et surface valides ---
    if not prix or prix <= 0 or not surface or surface <= 0:
        rejets_quarantaine.append({
            "id_mutation": id_mut,
            "motif": "PRIX_OU_SURFACE_INVALIDE",
            "lignes": liste_lignes,
        })
        continue

    # --- BARRIÈRE 3 : Calcul et contrôle du prix au m² ---
    # 3. Calculer prix_m2 (prix divisé par surface, arrondi à 2 décimales avec round(..., 2))
    prix_m2 = round((prix / surface), 2)  # À COMPLÉTER

    if prix_m2 < 500 or prix_m2 > 35000:
        rejets_quarantaine.append({
            "id_mutation": id_mut,
            "motif": "PRIX_M2_ABERRANT",
            "lignes": liste_lignes,
        })
        continue

    # --- DOSSIER VALIDÉ ---
    ventes_valides.append({
        "id_mutation": id_mut,
        "date_mutation": bien.get("date_mutation"),
        "code_commune": bien.get("code_commune"),
        "nom_commune": bien.get("nom_commune"),
        "code_postal": str(bien.get("code_postal") or ""),
        "code_departement": bien.get("code_departement"),
        "code_type_local": int(bien.get("code_type_local")),
        "type_local": bien.get("type_local"),
        "nature_mutation": bien.get("nature_mutation") or "Vente",
        "valeur_fonciere": float(prix),
        "surface_bati": float(surface),
        "surface_terrain": surface_terrain_totale,
        "nb_pieces": int(bien.get("nombre_pieces_principales") or 0),
        "nb_dependances": nb_dependances,
        "prix_m2": prix_m2,
        "latitude": bien.get("latitude"),
        "longitude": bien.get("longitude"),
    })

# ==============================================================================
# BILAN DU CONTRÔLE QUALITÉ
# ==============================================================================
print(f"📊 BILAN DU CONTRÔLE QUALITÉ (SUR {len(mutations)} VENTES UNIQUES) :")
print("-" * 60)
print(f"✅ Ventes valides prêtes pour fact_ventes     : {len(ventes_valides)}")
print(f"🚨 Dossiers envoyés en quarantine_ventes      : {len(rejets_quarantaine)}")
print("-" * 60)

compteur_motifs = {}
for r in rejets_quarantaine:
    m = r["motif"]
    compteur_motifs[m] = compteur_motifs.get(m, 0) + 1

for motif, nb in compteur_motifs.items():
    print(f"   -> {motif:<28} : {nb} dossier(s)")

if ventes_valides:
    ex = ventes_valides[0]
    print("-" * 60)
    print(
        f"🏡 Exemple validé -> {ex['id_mutation']} | {ex['nom_commune']} ({ex['code_departement']}) | "
        f"{ex['type_local']} {ex['surface_bati']} m² (+{ex['nb_dependances']} dép.) | "
        f"{ex['valeur_fonciere']:,.0f} € ({ex['prix_m2']:,.0f} €/m²)"
    )

NOMS_DEPARTEMENTS = {"06": "Alpes-Maritimes", "83": "Var"}
NOMS_MOIS = {
    1: "Janvier", 2: "Février", 3: "Mars", 4: "Avril",
    5: "Mai", 6: "Juin", 7: "Juillet", 8: "Août",
    9: "Septembre", 10: "Octobre", 11: "Novembre", 12: "Décembre",
}

db_path = os.path.join(DOSSIER, "dvf_cote_azur.db")
conn = sqlite3.connect(db_path)
cursor = conn.cursor()
cursor.execute("PRAGMA foreign_keys = ON;")

cursor.execute("SELECT code_type_local, id_type_bien FROM dim_type_bien;")
cache_types = dict(cursor.fetchall())

horodatage = datetime.now(timezone.utc).isoformat()
nb_inseres, nb_maj, nb_inchanges = 0, 0, 0

for v in ventes_valides:
    # A. Dimension Commune
    cursor.execute(
        """
        INSERT OR IGNORE INTO dim_commune
            (code_commune, nom_commune, code_postal, code_departement, nom_departement)
        VALUES (?, ?, ?, ?, ?);
        """,
        (
            v["code_commune"],
            v["nom_commune"],
            v["code_postal"],
            v["code_departement"],
            NOMS_DEPARTEMENTS[v["code_departement"]],
        ),
    )
    cursor.execute("SELECT id_commune FROM dim_commune WHERE code_commune = ?;", (v["code_commune"],))
    id_commune = cursor.fetchone()[0]

    # B. Dimension Date
    date_iso = v["date_mutation"]
    annee, mois, jour = map(int, date_iso.split("-"))
    id_date = int(f"{annee:04d}{mois:02d}{jour:02d}")
    semestre = "S1" if mois <= 6 else "S2"
    trimestre = f"T{(mois - 1) // 3 + 1}"

    cursor.execute(
        """
        INSERT OR IGNORE INTO dim_date
            (id_date, date_iso, annee, semestre, trimestre, mois, nom_mois)
        VALUES (?, ?, ?, ?, ?, ?, ?);
        """,
        (id_date, date_iso, annee, semestre, trimestre, mois, NOMS_MOIS[mois]),
    )

    id_type_bien = cache_types[v["code_type_local"]]

    # C. Calcul de l'empreinte SHA-256 pour le chargement incrémental
    empreinte = (
        f"{v['id_mutation']}|{date_iso}|{v['code_commune']}|{v['code_type_local']}|"
        f"{v['nature_mutation']}|{v['valeur_fonciere']}|{v['surface_bati']}|"
        f"{v['surface_terrain']}|{v['nb_pieces']}|{v['nb_dependances']}|"
        f"{v['latitude']}|{v['longitude']}"
    )
    row_hash = hashlib.sha256(empreinte.encode("utf-8")).hexdigest()

    cursor.execute("SELECT row_hash FROM fact_ventes WHERE id_mutation = ?;", (v["id_mutation"],))
    existant = cursor.fetchone()

    if existant is None:
        cursor.execute(
            """
            INSERT INTO fact_ventes (
                id_mutation, id_commune, id_type_bien, id_date, nature_mutation,
                valeur_fonciere, surface_bati, surface_terrain, nb_pieces, nb_dependances,
                prix_m2, latitude, longitude, row_hash, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                v["id_mutation"], id_commune, id_type_bien, id_date, v["nature_mutation"],
                v["valeur_fonciere"], v["surface_bati"], v["surface_terrain"],
                v["nb_pieces"], v["nb_dependances"], v["prix_m2"],
                v["latitude"], v["longitude"], row_hash, horodatage,
            ),
        )
        nb_inseres += 1
    elif existant[0] != row_hash:
        cursor.execute(
            """
            UPDATE fact_ventes SET
                id_commune = ?, id_type_bien = ?, id_date = ?, nature_mutation = ?,
                valeur_fonciere = ?, surface_bati = ?, surface_terrain = ?,
                nb_pieces = ?, nb_dependances = ?, prix_m2 = ?,
                latitude = ?, longitude = ?, row_hash = ?, updated_at = ?
            WHERE id_mutation = ?;
            """,
            (
                id_commune, id_type_bien, id_date, v["nature_mutation"],
                v["valeur_fonciere"], v["surface_bati"], v["surface_terrain"],
                v["nb_pieces"], v["nb_dependances"], v["prix_m2"],
                v["latitude"], v["longitude"], row_hash, horodatage,
                v["id_mutation"],
            ),
        )
        nb_maj += 1
    else:
        nb_inchanges += 1

# D. Chargement de la table quarantine_ventes (sans doublon si relance)
nb_quarantaine_ajoutes = 0
for r in rejets_quarantaine:
    premiere_ligne = r["lignes"][0] if r["lignes"] else {}
    cursor.execute(
        "SELECT 1 FROM quarantine_ventes WHERE id_mutation = ? AND motif_rejet = ?;",
        (r["id_mutation"], r["motif"]),
    )
    if cursor.fetchone() is None:
        cursor.execute(
            """
            INSERT INTO quarantine_ventes (
                id_mutation, date_mutation, code_departement, code_commune,
                motif_rejet, payload_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?);
            """,
            (
                r["id_mutation"],
                premiere_ligne.get("date_mutation"),
                premiere_ligne.get("code_departement"),
                premiere_ligne.get("code_commune"),
                r["motif"],
                json.dumps(r["lignes"], ensure_ascii=False),
                horodatage,
            ),
        )
        nb_quarantaine_ajoutes += 1

conn.commit()
conn.close()

print("-" * 60)
print("🗄️ BILAN DU CHARGEMENT SQLITE (dvf_cote_azur.db) :")
print(f"   -> Nouvelles ventes insérées (fact_ventes) : {nb_inseres}")
print(f"   -> Ventes mises à jour                     : {nb_maj}")
print(f"   -> Ventes inchangées (déjà en base)        : {nb_inchanges}")
print(f"   -> Rejets archivés (quarantine_ventes)     : {nb_quarantaine_ajoutes}")