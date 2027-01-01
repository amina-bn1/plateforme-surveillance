-- Tables de la plateforme de surveillance

CREATE TABLE capteurs (
    id   INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nom  TEXT NOT NULL UNIQUE,
    type TEXT NOT NULL,
    unite TEXT NOT NULL,
    min_possible DOUBLE PRECISION NOT NULL,
    max_possible DOUBLE PRECISION,
    intervalle_s INTEGER NOT NULL CHECK (intervalle_s > 0),
    seuil DOUBLE PRECISION NOT NULL,
    -- Pour les trois suivantes, NULL veut dire « vérification désactivée ».
    saut_max DOUBLE PRECISION, -- plus grand écart plausible entre deux mesures
    fige_apres INTEGER CHECK (fige_apres > 1), -- nombre de valeurs identiques suspect
    z_max DOUBLE PRECISION, -- plus grand Z-score accepté
    actif BOOLEAN NOT NULL DEFAULT TRUE, -- FALSE : on ne vérifie plus s'il est muet
    cree_le TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE mesures(
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    capteur_id INTEGER NOT NULL REFERENCES capteurs(id),
    valeur DOUBLE PRECISION NOT NULL,
    horodatage TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX mesures_capteur_horodatage_idx ON mesures (capteur_id, horodatage);

-- Une ligne par épisode : fin reste vide tant que le problème est en cours.
CREATE TABLE alertes (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    capteur_id INTEGER NOT NULL REFERENCES capteurs(id),
    type TEXT NOT NULL CHECK (type IN ('anomalie', 'panne')),
    valeur DOUBLE PRECISION, -- vide pour un capteur muet
    message TEXT NOT NULL,
    debut TIMESTAMPTZ NOT NULL DEFAULT now(),
    fin TIMESTAMPTZ
);
-- La base elle-même refuse deux alertes ouvertes pour le même capteur.
CREATE UNIQUE INDEX alertes_une_seule_ouverte_idx ON alertes (capteur_id) WHERE fin IS NULL;

INSERT INTO capteurs
    (nom, type, unite, min_possible, max_possible, intervalle_s, seuil, saut_max, fige_apres, z_max)
VALUES
    ('salle1-temp', 'temperature', '°C', 0, 50, 5, 30, 10, 60, 3.5),
    ('mac-charge-par-coeur', 'charge', 'processus/coeur', 0, NULL, 10, 1, NULL, NULL, NULL);
