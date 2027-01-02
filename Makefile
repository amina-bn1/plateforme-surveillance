# Raccourcis du projet. Exemple : make lancer-agent
.PHONY: lancer-agent tests

# Compile l'agent
agent: agent.c
	cc -Wall -Wextra -o agent agent.c

# Mesure la charge de la machine et l'envoie à l'API. Ctrl+C pour arrêter.
# Autre nom de capteur : make lancer-agent CAPTEUR=serveur1-charge
lancer-agent: agent
	set -a; . ./.env; set +a; ./agent $(CAPTEUR) | .venv/bin/python envoyer.py

tests:
	set -a; . ./.env; set +a; .venv/bin/python -m unittest
