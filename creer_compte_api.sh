#!/bin/bash
# Crée le compte de l'API et du surveillant, avec seulement les droits utiles.
# Exécuté automatiquement quand la base est créée.
set -e
psql -v ON_ERROR_STOP=1 -v mot_de_passe="$API_DB_PASSWORD" -U postgres <<'SQL'
BEGIN;
CREATE ROLE surveillance_api LOGIN PASSWORD :'mot_de_passe';
GRANT SELECT ON capteurs TO surveillance_api;
GRANT SELECT, INSERT ON mesures TO surveillance_api;
GRANT SELECT, INSERT ON alertes TO surveillance_api;
-- Fermer une alerte, c'est remplir sa colonne fin. Rien d'autre n'est modifiable.
GRANT UPDATE (fin) ON alertes TO surveillance_api;
-- SELECT ... FOR UPDATE exige un droit UPDATE sur au moins une colonne.
-- On donne id, car PostgreSQL refuse de toute façon qu'on lui choisisse une valeur.
GRANT UPDATE (id) ON capteurs TO surveillance_api;
COMMIT;
SQL
