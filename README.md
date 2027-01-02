# Plateforme de surveillance

[![Tests](https://github.com/amina-bn1/plateforme-surveillance/actions/workflows/tests.yml/badge.svg)](https://github.com/amina-bn1/plateforme-surveillance/actions/workflows/tests.yml)

**Est-ce un vrai problème, ou est-ce mon capteur qui ment ?**

Cette plateforme reçoit les mesures de capteurs, comme la température d'un local ou la charge d'une machine, et ouvre une alerte quand quelque chose ne va pas. Elle distingue deux cas :

- 🔴 **Anomalie** : le problème est probablement réel. *Exemple : le local surchauffe.*
- 🟠 **Panne** : le capteur est probablement en cause. *Exemple : il n'envoie plus rien, ou il indique 200 °C.*

![Tableau de bord pendant une surchauffe : la température atteint 42 °C, avec une anomalie en rouge pour le local et une panne en orange pour un capteur muet](images/tableau-de-bord.png)

```mermaid
flowchart LR
    C[Capteurs] -->|mesures| A[API et détection]
    A -->|mesures et alertes| B[(PostgreSQL)]
    S[Surveillant] -->|capteurs muets| B
    B --> G[Tableau de bord]
```

**Technologies :** Python, FastAPI, PostgreSQL, C, Grafana, Docker, GitHub Actions

## Démarrer

Il faut seulement [Docker](https://docs.docker.com/get-started/get-docker/).

1. Copier `.env.example` vers `.env`, puis choisir les quatre mots de passe et la clé d'API.
2. Tout démarrer :

   ```bash
   docker compose up -d --build
   ```

3. Ouvrir <http://127.0.0.1:3000/d/surveillance>, avec le compte `admin` et le mot de passe `GRAFANA_PASSWORD`.

Un capteur de température simulé envoie une mesure toutes les 5 secondes. L'autre capteur, `machine1-charge`, est signalé muet tant que son agent n'est pas lancé.

Pour tout arrêter sans perdre les données : `docker compose down`.

### Provoquer un problème

```bash
SCENARIO=surchauffe docker compose up -d --force-recreate simulateur
```

| Scénario | Résultat attendu |
| --- | --- |
| `surchauffe` | Une anomalie après environ 40 secondes, puis sa fermeture |
| `pic` | Aucune alerte : une seule valeur élevée ne suffit pas |
| `panne` | Une panne (200 °C), puis sa fermeture |
| `fige` | Une panne après 60 valeurs identiques (5 minutes) |

Revenir à la normale : `docker compose up -d simulateur`. Arrêter le simulateur avec `docker compose stop simulateur` produit une alerte de capteur muet après environ 15 secondes.

### Mesurer la charge de la machine

L'agent en C lit la charge réelle, divisée par le nombre de cœurs. Il roule en dehors de Docker, pour mesurer la vraie machine. Il faut Python 3.12, `make` et un compilateur C.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
make lancer-agent
```

Pour utiliser un autre nom de capteur, l'ajouter d'abord à la base :

```bash
docker exec -i surveillance-db psql -U postgres <<'SQL'
INSERT INTO capteurs (nom, type, unite, min_possible, intervalle_s, seuil)
VALUES ('serveur1-charge', 'charge', 'processus/coeur', 0, 10, 1);
SQL
make lancer-agent CAPTEUR=serveur1-charge
```

## Fonctionnement

```mermaid
flowchart LR
    S[simulateur.py] -->|tube| E1[envoyer.py]
    A[agent en C] -->|tube| E2[envoyer.py]
    E1 -->|HTTP et clé| API[api.py]
    E2 -->|HTTP et clé| API
    API -->|mesures et alertes| DB[(PostgreSQL)]
    V[surveillant.py] -->|capteurs muets| DB
    DB -->|lecture seule| G[Grafana]
```

Les sources affichent des mesures en JSON. `envoyer.py` les transmet à l'API, qui les valide, les enregistre dans PostgreSQL et met à jour les alertes. `surveillant.py` cherche les capteurs qui n'envoient plus rien.

Le tableau de bord est chargé depuis `grafana/dashboards/surveillance.json`. Pour le changer, il faut l'exporter depuis Grafana et remplacer ce fichier.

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

Après avoir créé `.venv` (voir « Mesurer la charge de la machine ») :

```bash
make tests
```

Les tests d'intégration créent une base temporaire, et sont ignorés si PostgreSQL est arrêté. À chaque push, GitHub Actions lance tous les tests avec une vraie base, puis démarre le projet avec Docker et vérifie qu'une mesure arrive dans la base.

### Mettre à jour une ancienne base

Une nouvelle base est créée avec `schema.sql`. Pour une base créée avant le module 3, appliquer plutôt les migrations, une seule fois et dans cet ordre (seulement la deuxième si la base date du module 3 ou 4) :

```bash
docker exec -i surveillance-db psql -U postgres -v ON_ERROR_STOP=1 < migrations/module3.sql
docker exec -i surveillance-db psql -U postgres -v ON_ERROR_STOP=1 < migrations/module5.sql
```

Pour une base créée avant l'ajout du compte de l'API, choisir `API_DB_PASSWORD` dans `.env`, puis créer ce compte :

```bash
docker compose up -d --wait db
docker exec surveillance-db /docker-entrypoint-initdb.d/3-compte-api.sh
docker compose up -d --build
```

### Choix de conception

- **Deux tables.** `capteurs` décrit chaque capteur (unité, limites, intervalle d'envoi) et `mesures` contient les valeurs reçues. Une mesure garde seulement le numéro de son capteur, ce qui évite de répéter sa description à chaque ligne.
- **Les valeurs impossibles sont conservées.** Un DHT11 mesure de 0 à 50 °C : une valeur de 200 °C indique une panne du capteur. La refuser effacerait la preuve de cette panne.
- **Une seule porte d'entrée.** Toutes les sources passent par l'API : la validation est écrite une seule fois, et les sources n'ont pas besoin du mot de passe de la base.
- **Un compte par besoin.** Grafana peut seulement lire. L'API et le surveillant peuvent ajouter des mesures, et ouvrir ou fermer des alertes, mais ne peuvent rien effacer.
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
- Le Z-score peut manquer une hausse très lente, car les mesures de référence montent aussi. Le seuil fixe finit par la détecter.
- Le Z-score ne fonctionne pas au démarrage : il lui faut au moins 20 mesures récentes. D'ici là, les autres vérifications continuent.
