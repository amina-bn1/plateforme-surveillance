# Plateforme de surveillance

Est-ce un vrai problème, ou est-ce mon capteur qui ment ?

Ce projet recueille des mesures réelles et simulées, les valide et les enregistre dans PostgreSQL. Il distingue une vraie anomalie d'un capteur défectueux avant d'ouvrir une alerte.

**Technologies :** C, Python, FastAPI, PostgreSQL, Grafana, Docker

**État :** l'API valide et enregistre les mesures, et la détection ouvre et ferme les alertes, et un tableau de bord affiche le tout. Prochaine étape : tout lancer en une commande.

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

### Lancer la base

1. Copier `.env.example` vers `.env`, puis choisir les mots de passe et une clé d'API.
2. Démarrer PostgreSQL et Grafana :

   ```bash
   docker compose up -d
   ```

Au premier démarrage, les tables sont créées automatiquement avec `schema.sql`.

Pour une base créée avant le module 3, appliquer plutôt les migrations, une seule fois et dans cet ordre (seulement la deuxième si la base date du module 3 ou 4) :

```bash
docker exec -i surveillance-db psql -U postgres -v ON_ERROR_STOP=1 < migrations/module3.sql
docker exec -i surveillance-db psql -U postgres -v ON_ERROR_STOP=1 < migrations/module5.sql
```

### Tableau de bord

Il est à l'adresse <http://127.0.0.1:3000/d/surveillance>, avec le compte `admin` et le mot de passe `GRAFANA_PASSWORD`. Il montre la courbe de température, la température actuelle, l'état des capteurs et les alertes en cours.

![Tableau de bord pendant une surchauffe : la température dépasse le seuil de 30 °C et une alerte est ouverte](images/tableau-de-bord.png)

Ici, le simulateur joue une surchauffe : la température franchit le seuil et une alerte s'ouvre. L'agent en C est arrêté, donc son capteur est signalé muet.

Il est chargé depuis `grafana/dashboards/surveillance.json`, et Grafana lit la base avec un compte qui ne peut rien modifier. Pour changer le tableau de bord, il faut l'exporter depuis Grafana et remplacer ce fichier.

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

`simulateur.py` invente des températures, et `agent` lit la charge réelle de la machine, divisée par son nombre de cœurs.

Pour surveiller une autre machine, ajouter son capteur à la base, puis donner ce nom à l'agent :

```bash
docker exec -i surveillance-db psql -U postgres <<'SQL'
INSERT INTO capteurs (nom, type, unite, min_possible, intervalle_s, seuil)
VALUES ('serveur1-charge', 'charge', 'processus/coeur', 0, 10, 1);
SQL
make lancer-agent CAPTEUR=serveur1-charge
```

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
- L'API se connecte à la base avec le compte `postgres`, qui a tous les droits. Il lui faudrait son propre compte, limité au nécessaire, comme celui de Grafana.
- Le Z-score peut manquer une hausse très lente, car les mesures de référence montent aussi. Le seuil fixe finit par la détecter.
- Le Z-score ne fonctionne pas au démarrage : il lui faut au moins 20 mesures récentes. D'ici là, les autres vérifications continuent.
