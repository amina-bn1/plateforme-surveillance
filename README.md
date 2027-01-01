# Plateforme de surveillance

Est-ce un vrai problème, ou est-ce mon capteur qui ment ?

Ce projet recueille des mesures réelles et simulées, les valide et les enregistre dans PostgreSQL. Il distingue une vraie anomalie d'un capteur défectueux avant d'ouvrir une alerte.

**Technologies :** C, Python, FastAPI, PostgreSQL, Docker

**État :** l'API valide et enregistre les mesures, et la détection ouvre et ferme les alertes. Prochaine étape : un tableau de bord.

## Fonctionnement

```mermaid
flowchart LR
    S[simulateur.py] -->|tube| E1[envoyer.py]
    A[agent en C] -->|tube| E2[envoyer.py]
    E1 -->|HTTP et clé| API[api.py]
    E2 -->|HTTP et clé| API
    API -->|mesures et alertes| DB[(PostgreSQL)]
    V[surveillant.py] -->|capteurs muets| DB
```

Les sources affichent des mesures en JSON. `envoyer.py` les transmet à l'API, qui les valide, les enregistre dans PostgreSQL et met à jour les alertes. `surveillant.py` cherche les capteurs qui n'envoient plus rien.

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

Pour une base créée avant le module 3, appliquer plutôt la migration, une seule fois :

```bash
docker exec -i surveillance-db psql -U postgres -v ON_ERROR_STOP=1 < migrations/module3.sql
```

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

`simulateur.py` invente des températures, et `agent` lit la charge réelle du Mac, divisée par son nombre de cœurs.

Dans un autre terminal, surveiller les capteurs muets :

```bash
python3 surveillant.py
```

### Provoquer un problème

```bash
python3 simulateur.py surchauffe | python3 envoyer.py
```

| Scénario | Résultat attendu |
| --- | --- |
| `surchauffe` | Une alerte d'anomalie, puis sa fermeture |
| `pic` | Aucune alerte |
| `panne` | Une alerte de panne (200 °C), puis sa fermeture |
| `fige` | Une alerte de panne après 60 valeurs identiques (5 minutes) |

Arrêter le simulateur produit une alerte de capteur muet après 15 secondes.

### Détection

Une alerte s'ouvre après trois mesures consécutives du même type, et se ferme après trois mesures normales.

| Vérification | Type d'alerte |
| --- | --- |
| Seuil dépassé | anomalie |
| Valeur inhabituelle (Z-score robuste) | anomalie |
| Valeur impossible pour le capteur | panne |
| Sauts brusques répétés | panne |
| Capteur figé ou muet | panne |

Les limites de chaque capteur sont dans la table `capteurs`. Une limite vide désactive la vérification.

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

Pour voir les alertes, la plus récente en premier :

```sql
SELECT capteurs.nom, alertes.type, alertes.message, alertes.valeur, alertes.debut, alertes.fin
FROM alertes
JOIN capteurs ON capteurs.id = alertes.capteur_id
ORDER BY alertes.debut DESC;
```

### Lancer les tests

Les tests d'intégration créent une base temporaire. Ils sont ignorés si PostgreSQL est arrêté ou si `.env` n'est pas chargé.

```bash
python3 -m unittest -v
```

### Choix de conception

- **Deux tables.** `capteurs` décrit chaque capteur (unité, limites, intervalle d'envoi) et `mesures` contient les valeurs reçues. Une mesure garde seulement le numéro de son capteur, ce qui évite de répéter sa description à chaque ligne.
- **Les valeurs impossibles sont conservées.** Un DHT11 mesure de 0 à 50 °C : une valeur de 200 °C indique une panne du capteur. La refuser effacerait la preuve de cette panne.
- **Une seule porte d'entrée.** Toutes les sources passent par l'API : la validation est écrite une seule fois, et les sources n'ont pas besoin du mot de passe de la base.
- **Une mesure défectueuse n'arrête rien.** L'API la refuse avec un code clair, et `envoyer.py` continue avec les suivantes.
- **Index sur `(capteur_id, horodatage)`.** La requête principale cherche un capteur précis, puis une période. Dans cet ordre, PostgreSQL trouve le capteur, puis lit seulement la période voulue.
- **Une alerte par épisode.** Une seule alerte peut être ouverte par capteur, et la base elle-même le garantit avec un index unique partiel.
- **La détection est isolée.** `detection.py` ne connaît ni la base ni l'API : il se teste seul et pourra être remplacé par un modèle.
- **La charge est divisée par le nombre de cœurs.** Le même seuil de 1 convient donc à toutes les machines.

### Limites connues

- Un seul saut brusque suivi de valeurs stables est traité comme un vrai changement : avec un seul capteur, on ne peut pas trancher.
- Un capteur réel très stable peut sembler figé. La limite de 60 valeurs convient au simulateur et devra être ajustée pour un DHT11.
- Si l'ordinateur se met en veille, tout s'arrête, et de courtes alertes de capteur muet peuvent apparaître au réveil.
- Après un silence, les mesures d'avant la coupure comptent encore si elles sont récentes : l'alerte peut donc se fermer dès la première nouvelle mesure normale.
- Les alertes sont enregistrées, mais personne n'est encore averti par courriel ou par message.
- L'horodatage est ajouté à la réception : une mesure envoyée en retard aura la mauvaise heure.
- Si l'API est arrêtée, les mesures envoyées pendant ce temps sont perdues.
- L'API utilise HTTP sans chiffrement et n'écoute que sur l'ordinateur local. La clé circulerait en clair sur un réseau.
