-- Schéma en Étoile (Star Schema) migré pour Microsoft Azure SQL Database
CREATE TABLE dim_commune (
    id_commune INT IDENTITY(1,1) PRIMARY KEY,
    code_commune NVARCHAR(10) NOT NULL UNIQUE,
    nom_commune NVARCHAR(150) NOT NULL,
    code_postal NVARCHAR(10),
    code_departement CHAR(2) NOT NULL CHECK (code_departement IN ('06', '83')),
    nom_departement NVARCHAR(100) NOT NULL
);

CREATE TABLE dim_type_bien (
    id_type_bien INT IDENTITY(1,1) PRIMARY KEY,
    code_type_local INT NOT NULL UNIQUE CHECK (code_type_local IN (1, 2)),
    type_local NVARCHAR(50) NOT NULL
);

CREATE TABLE dim_date (
    id_date INT PRIMARY KEY,
    date_iso DATE NOT NULL UNIQUE,
    annee INT NOT NULL,
    semestre CHAR(2) NOT NULL CHECK (semestre IN ('S1', 'S2')),
    trimestre CHAR(2) NOT NULL CHECK (trimestre IN ('T1', 'T2', 'T3', 'T4')),
    mois INT NOT NULL CHECK (mois BETWEEN 1 AND 12),
    nom_mois NVARCHAR(20) NOT NULL
);

CREATE TABLE fact_ventes (
    id_vente INT IDENTITY(1,1) PRIMARY KEY,
    id_mutation NVARCHAR(50) NOT NULL UNIQUE,
    id_commune INT NOT NULL REFERENCES dim_commune(id_commune),
    id_type_bien INT NOT NULL REFERENCES dim_type_bien(id_type_bien),
    id_date INT NOT NULL REFERENCES dim_date(id_date),
    nature_mutation NVARCHAR(100) NOT NULL,
    valeur_fonciere DECIMAL(14,2) NOT NULL CHECK (valeur_fonciere > 0),
    surface_bati DECIMAL(10,2) NOT NULL CHECK (surface_bati > 0),
    surface_terrain DECIMAL(10,2) DEFAULT 0,
    nb_pieces INT DEFAULT 0,
    nb_dependances INT DEFAULT 0,
    prix_m2 DECIMAL(10,2) NOT NULL CHECK (prix_m2 > 0),
    latitude DECIMAL(9,6),
    longitude DECIMAL(9,6),
    row_hash CHAR(64) NOT NULL,
    updated_at DATETIME2 NOT NULL
);

CREATE TABLE quarantine_ventes (
    id_rejet INT IDENTITY(1,1) PRIMARY KEY,
    id_mutation NVARCHAR(50),
    date_mutation NVARCHAR(30),
    code_departement NVARCHAR(10),
    code_commune NVARCHAR(10),
    motif_rejet NVARCHAR(255) NOT NULL,
    payload_json NVARCHAR(MAX) NOT NULL,
    created_at DATETIME2 NOT NULL
);