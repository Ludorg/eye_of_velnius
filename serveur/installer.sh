#!/bin/bash
# Installe le serveur de capteurs. Ne modifie pas le pare-feu.
# Relancable : les comptes et les mesures existants sont gardes.
set -euo pipefail
cd "$(dirname "$0")"
apt-get install -y --no-install-recommends mosquitto mosquitto-clients python3-paho-mqtt python3-serial
install -d /opt/capteurs; install -d -m 700 /etc/capteurs
install -m 644 serveur.py passerelle_microbit.py page.html /opt/capteurs/
install -m 755 ajouter_capteur.sh /opt/capteurs/
cat > /etc/mosquitto/capteurs.acl <<'A'
user serveur
topic read capteurs/#

pattern write capteurs/%u/+
A
cat > /etc/mosquitto/conf.d/capteurs.conf <<'A'
listener 1883 0.0.0.0
allow_anonymous false
password_file /etc/mosquitto/capteurs.passwd
acl_file /etc/mosquitto/capteurs.acl
A
if [ ! -f /etc/capteurs/serveur.env ]; then
    p=$(openssl rand -hex 24)
    (umask 077; printf 'MQTT_USER=serveur\nMQTT_PASS=%s\n' "$p" > /etc/capteurs/serveur.env
     : > /etc/mosquitto/capteurs.passwd)
    mosquitto_passwd -b /etc/mosquitto/capteurs.passwd serveur "$p"
fi
chown mosquitto: /etc/mosquitto/capteurs.passwd /etc/mosquitto/capteurs.acl
chmod 600 /etc/mosquitto/capteurs.passwd /etc/mosquitto/capteurs.acl
systemctl enable mosquitto; systemctl restart mosquitto
[ -f /etc/capteurs/bureau.env ] || /opt/capteurs/ajouter_capteur.sh bureau --env

[ -f /etc/capteurs/reglages.env ] || cat > /etc/capteurs/reglages.env <<'A'
# Apres modification : sudo systemctl restart capteurs-serveur
# Une moyenne enregistree toutes les N secondes (1 a 3600)
ENREGISTREMENT_S=10
# Lecture du DHT11 toutes les N secondes (3 minimum)
DHT11_S=10
A

service() { # nom, script, lignes en plus
cat > "/etc/systemd/system/$1.service" <<A
[Unit]
Description=$1
After=network-online.target mosquitto.service
Wants=network-online.target

[Service]
ExecStart=/usr/bin/python3 /opt/capteurs/$2
DynamicUser=yes
ProtectHome=yes
CapabilityBoundingSet=
RestrictAddressFamilies=AF_INET AF_INET6 AF_UNIX
MemoryMax=200M
Restart=always
RestartSec=5
$3

[Install]
WantedBy=multi-user.target
A
}
service capteurs-serveur serveur.py 'EnvironmentFile=/etc/capteurs/serveur.env
EnvironmentFile=/etc/capteurs/reglages.env
StateDirectory=capteurs
PrivateDevices=yes'
service capteurs-microbit passerelle_microbit.py 'EnvironmentFile=/etc/capteurs/bureau.env
SupplementaryGroups=dialout plugdev
DevicePolicy=closed
DeviceAllow=char-ttyACM rw'
# Sans ce module, DeviceAllow=char-ttyACM est sans effet si le micro:bit est
# absent au demarrage, et l'acces reste refuse quand on le branche.
echo cdc_acm > /etc/modules-load.d/capteurs.conf
modprobe cdc_acm
systemctl daemon-reload
systemctl enable capteurs-serveur capteurs-microbit
systemctl restart capteurs-serveur capteurs-microbit
