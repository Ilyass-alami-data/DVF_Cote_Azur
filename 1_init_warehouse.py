import os
import sqlite3

dossier = os.path.dirname(os.path.abspath(__file__))
db_path = os.path.join(dossier, "dvf_cote_azur.db")


def initialiser_entrepot():
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("PRAGMA foreign_keys = ON;")

    # 1. TABLES DE DIMENSIONS
    cursor.executescript("""
        CREATE TABLE IF NOT EXISTS dim_commune (
            id_commune INTEGER PRIMARY KEY AUTOINCREMENT,
            code_commune TEXT NOT NULL UNIQUE,
            nom_commune TEXT NOT NULL,
            code_postal TEXT,
            code_departement TEXT NOT NULL CHECK (code_departement IN ('06', '83')),
            nom_departement TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS dim_type_bien (
            id_type_bien INTEGER PRIMARY KEY AUTOINCREMENT,
            code_type_local INTEGER NOT NULL UNIQUE CHECK (code_type_local IN (1, 2)),
            type_local TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS dim_date (
            id_date INTEGER PRIMARY KEY,
            date_iso TEXT NOT NULL UNIQUE,
            annee INTEGER NOT NULL,
            semestre TEXT NOT NULL CHECK (semestre IN ('S1', 'S2')),
            trimestre TEXT NOT NULL CHECK (trimestre IN ('T1', 'T2', 'T3', 'T4')),
            mois INTEGER NOT NULL CHECK (mois BETWEEN 1 AND 12),
            nom_mois TEXT NOT NULL
        );
    """)

    # Pré-chargement des deux types de logements retenus dans le périmètre
    cursor.executemany(
        "INSERT OR IGNORE INTO dim_type_bien (code_type_local, type_local) VALUES (?, ?)",
        [(1, "Maison"), (2, "Appartement")],
    )

    # 2. TABLE DE FAITS (Chargement incrémental via row_hash SHA-256)
    cursor.executescript("""
        CREATE TABLE IF NOT EXISTS fact_ventes (
            id_vente INTEGER PRIMARY KEY AUTOINCREMENT,
            id_mutation TEXT NOT NULL UNIQUE,
            id_commune INTEGER NOT NULL,
            id_type_bien INTEGER NOT NULL,
            id_date INTEGER NOT NULL,
            nature_mutation TEXT NOT NULL,
            valeur_fonciere REAL NOT NULL CHECK (valeur_fonciere > 0),
            surface_bati REAL NOT NULL CHECK (surface_bati > 0),
            surface_terrain REAL DEFAULT 0,
            nb_pieces INTEGER DEFAULT 0,
            nb_dependances INTEGER DEFAULT 0,
            prix_m2 REAL NOT NULL CHECK (prix_m2 > 0),
            latitude REAL,
            longitude REAL,
            row_hash TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (id_commune) REFERENCES dim_commune(id_commune),
            FOREIGN KEY (id_type_bien) REFERENCES dim_type_bien(id_type_bien),
            FOREIGN KEY (id_date) REFERENCES dim_date(id_date)
        );
    """)

    # 3. TABLE DE QUARANTAINE (Data Quality / Dead-Letter Queue)
    cursor.executescript("""
        CREATE TABLE IF NOT EXISTS quarantine_ventes (
            id_rejet INTEGER PRIMARY KEY AUTOINCREMENT,
            id_mutation TEXT,
            date_mutation TEXT,
            code_departement TEXT,
            code_commune TEXT,
            motif_rejet TEXT NOT NULL,
            payload_json TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_fact_commune ON fact_ventes(id_commune);
        CREATE INDEX IF NOT EXISTS idx_fact_date ON fact_ventes(id_date);
        CREATE INDEX IF NOT EXISTS idx_fact_type ON fact_ventes(id_type_bien);
        CREATE INDEX IF NOT EXISTS idx_fact_hash ON fact_ventes(row_hash);
    """)

    conn.commit()
    conn.close()
    print(f"Entrepôt DVF Côte d'Azur créé avec succès : {db_path}")


if __name__ == "__main__":
    initialiser_entrepot()