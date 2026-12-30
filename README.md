# Plateforme de surveillance

Est-ce un vrai problème, ou est-ce mon capteur qui ment ?

Ce projet recueille des mesures réelles et simulées, les valide et les enregistre dans PostgreSQL. À terme, il distinguera une vraie anomalie d'un capteur défectueux avant d'envoyer une alerte.

**Technologies :** C, Python, PostgreSQL, Docker

**État :** l'enregistrement des mesures fonctionne. Prochaines étapes : une API, la détection d'anomalies et un tableau de bord.

## Module 1 : données (terminé)

Les sources affichent des mesures en JSON, et `inserer.py` les enregistre dans PostgreSQL.

### Lancer la base

1. Copier `.env.example` vers `.env` et choisir un mot de passe.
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

Puis lancer une source par terminal (Ctrl + C pour arrêter) :

```bash
python3 simulateur.py | python3 inserer.py   # températures simulées
./agent | python3 inserer.py                 # charge réelle du Mac
```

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
- **Une ligne défectueuse n'arrête pas le programme.** `inserer.py` ignore une ligne illisible ou un capteur inconnu, avec un message d'erreur, pour ne pas perdre les mesures suivantes.
- **Index sur `(capteur_id, horodatage)`.** La requête principale cherche un capteur précis, puis une période. Dans cet ordre, PostgreSQL trouve le capteur, puis lit seulement la période voulue.

### Limites connues

- L'horodatage est ajouté à la réception : une mesure envoyée en retard aura la mauvaise heure.
