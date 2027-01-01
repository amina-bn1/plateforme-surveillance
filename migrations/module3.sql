-- Met à jour une base créée avant la fin du module 3, sans perdre de données.
-- Une nouvelle base n'en a pas besoin : schema.sql suffit.
BEGIN;

ALTER TABLE capteurs
    ADD COLUMN saut_max DOUBLE PRECISION,
    ADD COLUMN fige_apres INTEGER CHECK (fige_apres > 1),
    ADD COLUMN z_max DOUBLE PRECISION,
    ADD COLUMN actif BOOLEAN NOT NULL DEFAULT TRUE,
    ADD COLUMN cree_le TIMESTAMPTZ NOT NULL DEFAULT now();

UPDATE capteurs SET saut_max = 10, fige_apres = 60, z_max = 3.5 WHERE nom = 'salle1-temp';
-- Remplacé par mac-charge-par-coeur : sinon, il serait signalé muet pour toujours.
UPDATE capteurs SET actif = FALSE WHERE nom = 'mac-charge';

CREATE TABLE IF NOT EXISTS alertes (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    capteur_id INTEGER NOT NULL REFERENCES capteurs(id),
    type TEXT NOT NULL CHECK (type IN ('anomalie', 'panne')),
    valeur DOUBLE PRECISION,
    debut TIMESTAMPTZ NOT NULL DEFAULT now(),
    fin TIMESTAMPTZ
);
ALTER TABLE alertes ADD COLUMN message TEXT NOT NULL DEFAULT '';
ALTER TABLE alertes ALTER COLUMN message DROP DEFAULT;
CREATE UNIQUE INDEX alertes_une_seule_ouverte_idx ON alertes (capteur_id) WHERE fin IS NULL;

-- Index du module 1, au cas où il manquerait.
CREATE INDEX IF NOT EXISTS mesures_capteur_horodatage_idx ON mesures (capteur_id, horodatage);

COMMIT;
