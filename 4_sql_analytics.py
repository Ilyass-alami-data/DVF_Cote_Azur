import os
import sqlite3
import pandas as pd

pd.set_option("display.width", 1000)
pd.set_option("display.max_columns", 12)

DOSSIER = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(DOSSIER, "dvf_cote_azur.db")

conn = sqlite3.connect(DB_PATH)

# ==============================================================================
# ANALYSE 1 : PALMARÈS & POIDS ÉCONOMIQUE DES COMMUNES
# ==============================================================================
requete_1_communes = """
WITH stats_communes AS (
    SELECT
        c.code_departement,
        c.nom_departement,
        c.nom_commune,
        COUNT(f.id_vente) AS nb_ventes,
        ROUND(AVG(f.prix_m2), 0) AS prix_m2_moyen,
        ROUND(SUM(f.valeur_fonciere), 0) AS volume_euros
    FROM fact_ventes f
    JOIN dim_commune c ON f.id_commune = c.id_commune
    GROUP BY c.code_departement, c.nom_departement, c.nom_commune
)
SELECT
    code_departement,
    nom_commune,
    nb_ventes,
    prix_m2_moyen,
    RANK() OVER (
        PARTITION BY code_departement
        ORDER BY prix_m2_moyen DESC
    ) AS rang_prix_dept,
    ROUND(volume_euros * 100.0 / SUM(volume_euros) OVER (PARTITION BY code_departement), 1) AS part_volume_dept_pct
FROM stats_communes
ORDER BY code_departement, rang_prix_dept;
"""

# ==============================================================================
# ANALYSE 2 : SEGMENTATION & ÉCART AU PRIX DE RÉFÉRENCE
# ==============================================================================
requete_2_opportunites = """
WITH benchmark_biens AS (
    SELECT
        f.id_mutation,
        c.code_departement,
        c.nom_commune,
        t.type_local,
        f.surface_bati,
        f.valeur_fonciere,
        f.prix_m2,
        ROUND(
            AVG(f.prix_m2) OVER (PARTITION BY c.code_departement, t.type_local),
            0
        ) AS ref_prix_m2_dept_type
    FROM fact_ventes f
    JOIN dim_commune c ON f.id_commune = c.id_commune
    JOIN dim_type_bien t ON f.id_type_bien = t.id_type_bien
)
SELECT
    id_mutation,
    code_departement,
    nom_commune,
    type_local,
    surface_bati,
    prix_m2,
    ref_prix_m2_dept_type,
    ROUND((prix_m2 - ref_prix_m2_dept_type) * 100.0 / ref_prix_m2_dept_type, 1) AS ecart_pct,
    CASE
        WHEN prix_m2 < ref_prix_m2_dept_type * 0.80 THEN 'Décote (> -20%)'
        WHEN prix_m2 > ref_prix_m2_dept_type * 1.25 THEN 'Prestige (> +25%)'
        ELSE 'Prix marché'
    END AS segment_marche
FROM benchmark_biens
ORDER BY ecart_pct ASC
LIMIT 12;
"""

# ==============================================================================
# ANALYSE 3 : TRAJECTOIRE QUOTIDIENNE & CHIFFRE D'AFFAIRES CUMULÉ
# ==============================================================================
requete_3_tendances = """
WITH activite_quotidienne AS (
    SELECT
        d.date_iso,
        d.nom_mois,
        COUNT(f.id_vente) AS nb_ventes_jour,
        ROUND(SUM(f.valeur_fonciere), 0) AS volume_jour_euros
    FROM fact_ventes f
    JOIN dim_date d ON f.id_date = d.id_date
    GROUP BY d.date_iso, d.nom_mois
)
SELECT
    date_iso,
    nb_ventes_jour,
    volume_jour_euros,
    LAG(volume_jour_euros) OVER (ORDER BY date_iso) AS volume_veille_euros,
    SUM(volume_jour_euros) OVER (
        ORDER BY date_iso
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS volume_cumule_euros
FROM activite_quotidienne
ORDER BY date_iso;
"""

# ==============================================================================
# ANALYSE 4 : GOUVERNANCE & TAUX DE REJET DATA QUALITY
# ==============================================================================
requete_4_qualite = """
WITH flux_consolide AS (
    SELECT c.code_departement, 'VALIDE' AS statut, 'OK' AS motif
    FROM fact_ventes f
    JOIN dim_commune c ON f.id_commune = c.id_commune
    UNION ALL
    SELECT code_departement, 'REJETE' AS statut, motif_rejet AS motif
    FROM quarantine_ventes
)
SELECT
    code_departement,
    COUNT(*) AS total_dossiers_traites,
    SUM(CASE WHEN statut = 'VALIDE' THEN 1 ELSE 0 END) AS dossiers_valides,
    SUM(CASE WHEN statut = 'REJETE' THEN 1 ELSE 0 END) AS dossiers_rejetes,
    ROUND(
        SUM(CASE WHEN statut = 'REJETE' THEN 1 ELSE 0 END) * 100.0 / COUNT(*),
        1
    ) AS taux_rejet_pct
FROM flux_consolide
GROUP BY code_departement
ORDER BY code_departement;
"""

analyses = [
    ("1. PALMARÈS & POIDS ÉCONOMIQUE DES COMMUNES", requete_1_communes),
    ("2. TOP 12 DES BIENS EN DÉCOTE PAR RAPPORT À LEUR MARCHÉ LOCAL", requete_2_opportunites),
    ("3. TRAJECTOIRE QUOTIDIENNE & VOLUME CUMULÉ", requete_3_tendances),
    ("4. AUDIT DE QUALITÉ DES DONNÉES (DATA OBSERVABILITY)", requete_4_qualite),
]

for titre, sql in analyses:
    print("\n" + "=" * 85)
    print(f"📊 {titre}")
    print("=" * 85)
    df_res = pd.read_sql_query(sql, conn)
    print(df_res.to_string(index=False))

conn.close()