#!/bin/bash
# Installe la lecture d'un DHT11 (GPIO 4) sur un Raspberry Pi, vers le serveur.
# Usage : sudo ./installer_dht11.sh    (a cote : passerelle_dht11.py et dht11.env)
# Ne touche ni au pare-feu, ni a YunoHost. La broche est active au redemarrage.
set -euo pipefail
cd "$(dirname "$0")"
[ -f dht11.env ] && grep -q '^MQTT_PASS=' dht11.env || { echo "dht11.env manquant"; exit 1; }
C=/boot/firmware/config.txt; [ -f $C ] || C=/boot/config.txt; [ -f $C ] || { echo "config.txt introuvable"; exit 1; }
dpkg -s python3-paho-mqtt >/dev/null 2>&1 || apt-get install -y --no-install-recommends python3-paho-mqtt
install -d /opt/capteurs; install -d -m 700 /etc/capteurs
install -m 644 passerelle_dht11.py /opt/capteurs/
install -m 600 dht11.env /etc/capteurs/dht11.env
if ! grep -q '^dtoverlay=dht11' $C; then
    cp -n $C $C.avant-capteurs
    printf '\n[all]\n# Capteur DHT11 (Eye of Velnius)\ndtoverlay=dht11,gpiopin=4\n' >> $C
fi
cat > /etc/systemd/system/capteurs-dht11.service <<'A'
[Unit]
Description=capteurs-dht11
After=network-online.target
Wants=network-online.target

[Service]
ExecStart=/usr/bin/python3 /opt/capteurs/passerelle_dht11.py
EnvironmentFile=/etc/capteurs/dht11.env
DynamicUser=yes
ProtectHome=yes
PrivateDevices=yes
CapabilityBoundingSet=
RestrictAddressFamilies=AF_INET AF_INET6 AF_UNIX
MemoryMax=100M
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
A
systemctl daemon-reload
systemctl enable capteurs-dht11
echo "Pret. Eteindre le Pi, cabler le DHT11, puis rallumer."
