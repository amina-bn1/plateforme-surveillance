-- Module 1 : tables de la plateforme de surveillance

CREATE TABLE capteurs (
    id   INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nom  TEXT NOT NULL UNIQUE,
    type TEXT NOT NULL,
    unite TEXT NOT NULL,
    min_possible DOUBLE PRECISION NOT NULL,
    max_possible DOUBLE PRECISION,
    intervalle_s INTEGER NOT NULL CHECK (intervalle_s > 0)
);

CREATE TABLE mesures(
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    capteur_id INTEGER NOT NULL REFERENCES capteurs(id),
    valeur DOUBLE PRECISION NOT NULL,
    horodatage TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX mesures_capteur_horodatage_idx ON mesures (capteur_id, horodatage);

INSERT INTO capteurs (nom, type, unite, min_possible, max_possible, intervalle_s)
VALUES
    ('salle1-temp', 'temperature', '°C', 0, 50, 5),
    ('mac-charge', 'charge', 'processus', 0, NULL, 10);