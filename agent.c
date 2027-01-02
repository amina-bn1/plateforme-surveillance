/* Affiche la charge de la machine en JSON, une ligne par intervalle.
 *
 * Compiler : cc -Wall -Wextra -o agent agent.c
 * Essai    : ./agent   (compare avec la commande uptime)
 * Autre nom de capteur : ./agent serveur1-charge
 */
#include <stdio.h>
#include <stdlib.h> /* getloadavg */
#include <unistd.h> /* sleep */

#define INTERVALLE_S 10
#define NOM_PAR_DEFAUT "machine1-charge"

int main(int argc, char *argv[])
{
    const char *nom_capteur = NOM_PAR_DEFAUT;
    if (argc > 1) {
        nom_capteur = argv[1];
    }

    long nb_coeurs = sysconf(_SC_NPROCESSORS_ONLN);
    if (nb_coeurs < 1) {
        fprintf(stderr, "nombre de coeurs introuvable\n");
        return 1;
    }

    while (1) {
        double charge[1];

        if (getloadavg(charge, 1) != 1) {
            fprintf(stderr, "lecture de la charge impossible\n");
            return 1;
        }

        printf("{\"capteur\": \"%s\", \"valeur\": %.2f}\n", nom_capteur, charge[0]/nb_coeurs);
        fflush(stdout);
        sleep(INTERVALLE_S);
    }
    return 0;
}
