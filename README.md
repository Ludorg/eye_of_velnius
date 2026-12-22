# <img src="docs/images/symbole.svg" width="48" alt=""> Eye of Velnius

*Sous l'œil de Velnius, dieu du Ciel et du Temps.*

Température et humidité des pièces de la maison, enregistrées sur un Raspberry Pi 400 et affichées dans une page web. Tout reste sur le réseau local, sans service en ligne.

![Page web, une courbe par pièce (données simulées)](docs/images/page-par-piece.png)

*Captures réalisées avec des données simulées.*

## Comment ça marche

1. Chaque capteur publie un nombre en MQTT, sur `capteurs/<nom>/<grandeur>`, par exemple `capteurs/cuisine/temperature`.
2. Mosquitto, sur le Pi 400, reçoit ces messages. Chaque capteur a son propre compte.
3. `serveur.py` enregistre une moyenne toutes les 10 s dans SQLite et garde deux ans d'historique.
4. `page.html` affiche les valeurs, les courbes et un voyant d'état par capteur, sur le port 8080. Les valeurs suspectes sont signalées.

Le détail est dans le [dossier de conception](docs/conception.md).

## Contenu

| Dossier | Contenu |
|---|---|
| [`serveur/`](serveur) | serveur, page web, passerelle du micro:bit, installation et tests |
| [`capteurs/esp32/`](capteurs/esp32) | ESP32 et DHT11 en Wi-Fi (ESPHome) : partie commune, un fichier par pièce, diagnostic |
| [`capteurs/microbit/`](capteurs/microbit) | micro:bit V2 (MicroPython) : mesure et affichage sur la grille de LED |
| [`capteurs/dht11-raspberry/`](capteurs/dht11-raspberry) | DHT11 relié à un Raspberry Pi : lecture et installation |
| [`docs/`](docs) | [conception](docs/conception.md), [câblage et paramètres](docs/cablage-et-parametres.md), images |

## Installer le serveur

Sur un Raspberry Pi sous Debian ou Raspberry Pi OS :

```bash
cd serveur && sudo ./installer.sh
```

Le script installe Mosquitto et les services, et génère les mots de passe. Il ne touche pas au pare-feu : ouvrir les ports 1883 et 8080 au réseau local seulement.

L'adresse du serveur, `192.168.1.145`, est à adapter dans `capteurs/esp32/base.yaml` et `dht11.env`.

## Ajouter un capteur ESP32

Câblage du DHT11 : VCC sur 3V3, DATA sur GPIO 4, GND sur GND.

1. Sur le serveur, créer le compte. Le mot de passe s'affiche une seule fois :

   ```bash
   sudo /opt/capteurs/ajouter_capteur.sh cuisine
   ```

2. Dans `capteurs/esp32`, copier `secrets.yaml.example` en `secrets.yaml`, puis remplir le Wi-Fi et les mots de passe.
3. Compiler et envoyer le programme avec [ESPHome](https://esphome.io) :

   ```bash
   esphome run cuisine.yaml
   ```

Pour une nouvelle pièce, copier un fichier de pièce et changer le nom. Pour l'afficher avec accents et espaces, l'ajouter à `PIECES` dans `serveur/page.html`.

Si un DHT11 ne répond pas, `diagnostic.yaml` cherche par USB sur quelle broche il est relié. Il faut ensuite remettre le programme de la pièce.

## Micro:bit

Envoyer `capteurs/microbit/main.py` avec l'[éditeur Python du micro:bit](https://python.microbit.org) ou `uflash`, puis relier la carte au Pi 400 avec un câble USB qui transmet les données. Bouton A ou mouvement : afficher. Bouton B : éteindre.

## Tests

Sans matériel ni installation :

```bash
cd serveur && python3 -m unittest -q test_capteurs
```

## Sécurité

- **Aucun mot de passe n'est dans ce dépôt.** `secrets.yaml` et les fichiers `.env` sont ignorés par git ; seuls des exemples vides sont fournis.
- La page n'a pas de mot de passe et MQTT n'est pas chiffré. Ne jamais ouvrir les ports 1883 et 8080 sur la box.

## État au 22 décembre 2026

- **En service :** Cuisine, Chambre 1, Chambre 2 (ESP32), Bureau (micro:bit), Salon (DHT11 sur un Raspberry Pi YunoHost).
- **À remplacer :** le DHT11 de la Chambre 2, dont l'humidité est fausse.
- **Prévu :** capteur extérieur, pluviomètre, accès hors de la maison.

## Histoire du projet

L'idée date de 2022 : des ESP32 et des DHT11 répartis dans la maison, un Raspberry Pi au centre. La première version prévoyait déjà trois ESP32, un pluviomètre et un capteur de lumière, avec des affichages Bureau, Salon et Extérieur.

La version de 2026 reprend ce concept, mais aucun code ni historique git. Elle a été réalisée avec [Claude](https://claude.com/claude-code) (Anthropic).

| | 2022-2023 | 2026 |
|---|---|---|
| Programme de l'ESP32 | C++ Arduino, avec PlatformIO | ESPHome |
| Envoi des mesures | HTTP, en JSON | MQTT |
| Réception | Node-RED | Mosquitto et `serveur.py` |
| Stockage | fichier ; InfluxDB et Telegraf en préparation | SQLite |
| Affichage | tableau de bord Node-RED ; Grafana en préparation | page web intégrée |
| Autres capteurs | pluviomètre et lumière, prévus | micro:bit ; extérieur et pluviomètre, prévus |

La première version est conservée dans la branche [`historique`](https://github.com/Ludorg/eye_of_velnius/tree/historique).

## Le nom

[Velnius](https://greyhawkonline.com/greyhawkwiki/Velnius) est le dieu oeridien du Ciel et du Temps dans Greyhawk, un univers de Donjons & Dragons. Son symbole est un oiseau perché sur un nuage.

## Licence

[MIT](LICENSE) : réutilisation libre, à condition de conserver la mention de licence. Elle porte sur les deux versions, branches `claude` et `historique`.
