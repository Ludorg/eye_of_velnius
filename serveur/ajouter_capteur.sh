#!/bin/bash
# Cree (ou renouvelle) le compte MQTT d'un capteur.
# Usage : sudo /opt/capteurs/ajouter_capteur.sh salon
set -euo pipefail
nom=${1:-}
[[ $nom =~ ^[a-z0-9_-]{1,32}$ && $nom != serveur ]] || { echo "Nom invalide : a-z 0-9 _ - (32 max)"; exit 1; }
passe=$(openssl rand -hex 12)
mosquitto_passwd -b /etc/mosquitto/capteurs.passwd "$nom" "$passe"
systemctl reload mosquitto
if [ "${2:-}" = --env ]; then
    (umask 077; printf 'MQTT_USER=%s\nMQTT_PASS=%s\n' "$nom" "$passe" > "/etc/capteurs/$nom.env")
else
    echo "Utilisateur : $nom"; echo "Mot de passe : $passe"; echo "Sujets : capteurs/$nom/temperature, capteurs/$nom/humidite..."
fi
