#!/bin/bash
# Crée le compte de Grafana, qui peut seulement lire.
# Exécuté automatiquement quand la base est créée.
set -e
psql -v ON_ERROR_STOP=1 -v mot_de_passe="$GRAFANA_DB_PASSWORD" -U postgres <<'SQL'
CREATE ROLE grafana_lecture LOGIN PASSWORD :'mot_de_passe';
GRANT SELECT ON capteurs, mesures, alertes TO grafana_lecture;
SQL
