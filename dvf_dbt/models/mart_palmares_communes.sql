WITH stats_communes AS (
    SELECT
        c.code_departement,
        c.nom_departement,
        c.nom_commune,
        COUNT(f.id_vente) AS nb_ventes,
        ROUND(AVG(f.prix_m2), 0) AS prix_m2_moyen,
        ROUND(SUM(f.valeur_fonciere), 0) AS volume_euros
    FROM {{ source('dvf_warehouse', 'fact_ventes') }} f
    JOIN {{ source('dvf_warehouse', 'dim_commune') }} c
        ON f.id_commune = c.id_commune
    GROUP BY c.code_departement, c.nom_departement, c.nom_commune
)
SELECT
    code_departement,
    nom_departement,
    nom_commune,
    nb_ventes,
    prix_m2_moyen,
    volume_euros,
    RANK() OVER (
        PARTITION BY code_departement
        ORDER BY prix_m2_moyen DESC
    ) AS rang_prix_dept,
    ROUND(
        volume_euros * 100.0 / SUM(volume_euros) OVER (PARTITION BY code_departement),
        1
    ) AS part_volume_dept_pct
FROM stats_communes