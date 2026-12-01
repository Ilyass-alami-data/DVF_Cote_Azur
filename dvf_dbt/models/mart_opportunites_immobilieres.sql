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
    FROM {{ source('dvf_warehouse', 'fact_ventes') }} f
    JOIN {{ source('dvf_warehouse', 'dim_commune') }} c
        ON f.id_commune = c.id_commune
    JOIN {{ source('dvf_warehouse', 'dim_type_bien') }} t
        ON f.id_type_bien = t.id_type_bien
)
SELECT
    id_mutation,
    code_departement,
    nom_commune,
    type_local,
    surface_bati,
    valeur_fonciere,
    prix_m2,
    ref_prix_m2_dept_type,
    ROUND((prix_m2 - ref_prix_m2_dept_type) * 100.0 / ref_prix_m2_dept_type, 1) AS ecart_pct,
    CASE
        WHEN prix_m2 < ref_prix_m2_dept_type * 0.80 THEN 'Decote'
        WHEN prix_m2 > ref_prix_m2_dept_type * 1.25 THEN 'Prestige'
        ELSE 'Marche'
    END AS segment_marche
FROM benchmark_biens