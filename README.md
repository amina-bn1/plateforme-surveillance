# Plateforme de surveillance

Est-ce un vrai problème, ou est-ce mon capteur qui ment ?

Ce projet recueille des mesures réelles et simulées, les valide et les enregistre dans PostgreSQL. À terme, il distinguera une vraie anomalie d'un capteur défectueux avant d'envoyer une alerte.

**Technologies :** C, Python, FastAPI, PostgreSQL, Docker

**État :** les sources envoient leurs mesures à une API, qui les valide et les enregistre. Prochaines étapes : la détection d'anomalies et un tableau de bord.

## Fonctionnement

```mermaid
flowchart LR
    S[simulateur.py] -->|tube| E1[envoyer.py]
    A[agent en C] -->|tube| E2[envoyer.py]
    E1 -->|HTTP et clé| API[api.py]
    E2 -->|HTTP et clé| API
    API --> DB[(PostgreSQL)]
```

Les sources affichent des mesures en JSON. `envoyer.py` les transmet à l'API, qui les valide et les enregistre dans PostgreSQL.

### Lancer la base

1. Copier `.env.example` vers `.env`, puis choisir un mot de passe et une clé d'API.
2. Démarrer PostgreSQL :

   ```bash
   docker run --name surveillance-db --env-file .env -p 127.0.0.1:5433:5432 -v surveillance-data:/var/lib/postgresql/data -d postgres:17
   ```

3. Créer les tables :

   ```bash
   docker exec -i surveillance-db psql -U postgres -v ON_ERROR_STOP=1 < schema.sql
   ```

Ces étapes se font une seule fois. Ensuite, `docker start surveillance-db` suffit pour redémarrer la base.

### Envoyer des mesures

Une seule fois, préparer l'environnement :

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cc -Wall -Wextra -o agent agent.c
```

Dans chaque nouveau terminal :

```bash
source .venv/bin/activate
set -a; source .env; set +a
```

Lancer l'API dans un premier terminal :

```bash
fastapi dev api.py
```

Puis lancer une source par terminal (Ctrl + C pour arrêter) :

```bash
python3 simulateur.py | python3 envoyer.py
./agent | python3 envoyer.py
```

`simulateur.py` invente des températures, et `agent` lit la charge réelle du Mac.

### Réponses de l'API

| Code | Sens |
| --- | --- |
| 201 | Mesure enregistrée |
| 401 | Clé d'API absente ou invalide |
| 404 | Capteur inconnu |
| 422 | Données invalides |
| 503 | Base de données inaccessible |

La documentation interactive est à l'adresse <http://127.0.0.1:8000/docs>.

### Consulter les mesures

```bash
docker exec -it surveillance-db psql -U postgres
```

```sql
SELECT capteurs.nom, mesures.valeur, capteurs.unite, mesures.horodatage
FROM mesures
JOIN capteurs ON capteurs.id = mesures.capteur_id
WHERE capteurs.nom = 'salle1-temp'
  AND mesures.horodatage > now() - INTERVAL '1 hour'
ORDER BY mesures.horodatage;
```

### Lancer les tests

```bash
python3 -m unittest -v
```

### Choix de conception

- **Deux tables.** `capteurs` décrit chaque capteur (unité, limites, intervalle d'envoi) et `mesures` contient les valeurs reçues. Une mesure garde seulement le numéro de son capteur, ce qui évite de répéter sa description à chaque ligne.
- **Les valeurs impossibles sont conservées.** Un DHT11 mesure de 0 à 50 °C : une valeur de 200 °C indique une panne du capteur. La refuser effacerait la preuve de cette panne.
- **Une seule porte d'entrée.** Toutes les sources passent par l'API : la validation est écrite une seule fois, et les sources n'ont pas besoin du mot de passe de la base.
- **Une mesure défectueuse n'arrête rien.** L'API la refuse avec un code clair, et `envoyer.py` continue avec les suivantes.
- **Index sur `(capteur_id, horodatage)`.** La requête principale cherche un capteur précis, puis une période. Dans cet ordre, PostgreSQL trouve le capteur, puis lit seulement la période voulue.

### Limites connues

- L'horodatage est ajouté à la réception : une mesure envoyée en retard aura la mauvaise heure.
- Si l'API est arrêtée, les mesures envoyées pendant ce temps sont perdues.
- L'API utilise HTTP sans chiffrement et n'écoute que sur l'ordinateur local. La clé circulerait en clair sur un réseau.
