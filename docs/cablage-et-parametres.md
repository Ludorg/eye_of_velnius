# Capteurs maison : paramètres et câblage

22 décembre 2026

L’application Eye of Velnius suit cinq pièces. Elles envoient leurs mesures au Raspberry Pi 400, qui les enregistre et les affiche sur [192.168.1.145:8080](http://192.168.1.145:8080), depuis le réseau de la maison.

## Les cinq pièces

| Pièce | Identifiant | Matériel | Mesures | Reste à faire |
| --- | --- | --- | --- | --- |
| Salon | `salon` | DHT11 sur Pi 4 YunoHost | température, humidité | rien, en service |
| Cuisine | `cuisine` | DHT11 sur ESP32 | température, humidité | rien, en service |
| Bureau | `bureau` | micro:bit en USB sur le Pi 400 | température | rien, en service |
| Chambre 1 | `chambre-1` | DHT11 sur ESP32 | température, humidité | rien, en service |
| Chambre 2 | `chambre-2` | DHT11 sur ESP32 | température, humidité | remplacer le DHT11 : humidité fausse |

L’identifiant doit être écrit exactement ainsi : la page le remplace par le vrai nom de la pièce. Bureau et Cuisine ont gardé les mesures prises pendant les tests.

Matériel total : 3 ESP32, 4 DHT11, un chargeur USB par ESP32, et une résistance de 4,7 à 10 kΩ par DHT11 nu à 4 broches.

## Câblage

**Toujours câbler hors tension, et alimenter le DHT11 en 3,3 V, jamais en 5 V.** L’ordre des broches change d’un module à l’autre : suivre les inscriptions du module, pas sa position.

| Fil du DHT11 | ESP32 | Pi 4 (Salon) | Pi 400 (essais) |
| --- | --- | --- | --- |
| VCC ou + | 3V3 | broche 1 | broche 1 |
| DATA ou S | GPIO 4 | broche 7 (GPIO 4) | broche 7 (GPIO 4) |
| GND ou − | GND | broche 9 | broche 9 |

- **Module à 3 broches :** la résistance est en général déjà dessus, trois fils suffisent.
- **DHT11 nu à 4 broches :** ajouter une résistance de 4,7 à 10 kΩ entre DATA et 3,3 V. La troisième broche reste libre.
- **Pi 4 et Pi 400 :** les broches 1, 7 et 9 sont dans la même rangée, en 1re, 4e et 5e position. L’autre rangée commence par deux broches en 5 V : ne pas s’y brancher.
- **Pi 400 :** le connecteur est inversé par rapport à un Pi 4. Partir du repère 1 marqué sur le boîtier.
- **Emplacement :** garder le capteur à quelques centimètres de la carte, loin d’un radiateur, d’une fenêtre ou du soleil.

### Micro:bit (Bureau)

Un seul câble USB vers le Pi 400, et il doit transmettre les données. Un câble de charge allume le micro:bit, mais aucune mesure n’arrive.

## Paramètres

Aucun mot de passe n’est noté ici : ils restent dans les fichiers indiqués.

### Serveur (Pi 400)

| Paramètre | Valeur |
| --- | --- |
| Adresse | `192.168.1.145`, à réserver dans la box |
| Page web | port 8080, réseau local, sans mot de passe |
| MQTT | port 1883, réseau local, un compte par capteur |
| Sujets MQTT | `capteurs/<identifiant>/temperature` et `capteurs/<identifiant>/humidite` |
| Enregistrement | une moyenne toutes les 10 s (`ENREGISTREMENT_S`) |
| Lecture du DHT11 sur Raspberry Pi | toutes les 10 s, 3 s minimum (`DHT11_S`) |
| Fichier des réglages | `/etc/capteurs/reglages.env` |
| Base de données | `/var/lib/capteurs/mesures.db`, pas encore sauvegardée |

### ESP32

| Paramètre | Valeur |
| --- | --- |
| Modèle | ESP32 classique, `esp32dev` dans ESPHome |
| Broche DATA | GPIO 4 |
| Fréquence d’envoi | 10 s |
| Wi-Fi | réseau 2,4 GHz, pas le réseau invité |
| Configuration | un fichier par pièce dans `capteurs/esp32` |
| Mots de passe | `capteurs/esp32/secrets.yaml`, à créer depuis `secrets.yaml.example` |

### Micro:bit

| Paramètre | Valeur | Effet |
| --- | --- | --- |
| `CORRECTION` | 0 | degrés ajoutés à la mesure, par exemple −1.5 |
| `PASSAGES` | 3 | défilements avant extinction |
| `DELAI` | 130 | vitesse du texte, en ms par colonne |
| `SEUIL_MOUVEMENT` | 200 | plus petit = plus sensible |
| `ROTATION_AUTO` | True | le texte suit l’orientation |
| `DETECTION_MOUVEMENT` | True | un mouvement rallume l’affichage |
| `TEMOIN` | True | une LED clignote toutes les 10 s en veille |

Ces réglages sont au début de `capteurs/microbit/main.py`. Il faut reflasher la carte après un changement.

## Installer chaque capteur

### Cuisine et les deux chambres (ESP32)

À refaire pour chaque pièce, avec son identifiant. Exemple pour la cuisine :

1. Câbler le DHT11, ESP32 débranché.
2. Sur le Pi 400, créer le compte. La commande affiche le mot de passe une seule fois :

```bash
sudo /opt/capteurs/ajouter_capteur.sh cuisine
```

3. Sur le PC, dans `capteurs/esp32`, ajouter ce mot de passe à `secrets.yaml` sous le nom `mqtt_cuisine`.
4. Copier le fichier d’une autre pièce en `cuisine.yaml`, puis y mettre `nom: cuisine` et `mqtt_passe: !secret mqtt_cuisine`. Le reste est commun à toutes les pièces, dans `base.yaml`.
5. Compiler, puis flasher par USB depuis Windows. Le premier flashage par WSL n’est pas fiable, car `usbipd` perd des données.

```bash
esphome compile cuisine.yaml
```

6. Vérifier que « Cuisine » apparaît sur la page, puis brancher l’ESP32 sur un chargeur dans la pièce.

Les mises à jour suivantes se font par Wi-Fi, sans câble, en une dizaine de secondes. L’adresse de l’ESP32 peut changer : la box l’indique.

### Salon (Pi 4 YunoHost)

Prévoir une coupure de YunoHost pour le câblage et le redémarrage.

1. Créer le compte `salon` sur le Pi 400, comme pour la cuisine.
2. Copier le dossier `capteurs/dht11-raspberry` sur le Pi 4, et y créer `dht11.env` depuis `dht11.env.example`.
3. Lancer `sudo ./installer_dht11.sh` : il installe le service et active la broche du capteur au prochain démarrage.
4. Sauvegarder YunoHost, éteindre le Pi 4, câbler le DHT11, puis rallumer.

### Bureau (micro:bit)

Fait : le service `capteurs-microbit` utilise le compte `bureau`, et l’historique de test est rattaché au bureau.

### À décider ou à fournir

- [ ] Garder le DHT11 du Pi 400 pour avoir l’humidité du bureau (il faudrait alors 5 DHT11)
- [ ] Réserver l’adresse du Pi 400 dans la box

## En cas de problème

| Symptôme | À vérifier |
| --- | --- |
| Voyant rouge (rien depuis 20 min) | alimentation, puis Wi-Fi ou câble USB |
| Voyant orange | texte de la tuile : valeur suspecte, mesure manquante ou retard |
| Micro:bit allumé mais absent | câble de charge sans données |
| ESP32 jamais apparu | Wi-Fi en 2,4 GHz, identifiant et mot de passe MQTT |
| ESP32 connecté sans mesures | fil DATA sur GPIO 4, résistance si DHT11 nu |
| Page inaccessible | même réseau que le Pi 400, adresse commençant par `http://` |
| Salon muet | câblage, puis sur le Pi 4 : `sudo journalctl -u capteurs-dht11 -n 20` |

État des services, sur le Pi 400 :

```bash
systemctl status mosquitto capteurs-serveur capteurs-microbit
```

Appliquer un changement de `reglages.env` :

```bash
sudo systemctl restart capteurs-serveur
```

## Pour plus tard

Trois ajouts sont prévus à Eye of Velnius : un capteur extérieur, un pluviomètre et l’accès hors de la maison. Rien n’est commencé.

### Capteur extérieur

- **Modèle :** SHT31, BME280 (donne aussi la pression) ou DHT22. Pas de DHT11, qui ne mesure pas sous 0 °C.
- **Boîtier :** ventilé, à l’abri de la pluie et du soleil direct.
- **Alimentation :** une prise proche est le plus simple. Sur batterie, l’ESP32 doit dormir entre deux envois.
- **Dans l’application :** une échelle à part, pour ne pas écraser les courbes des pièces.

### Pluviomètre

- **Modèle :** à augets basculants. Chaque bascule correspond à une petite quantité de pluie, comptée par l’ESP32.
- **Raccordement :** possible sur le même ESP32 que le capteur extérieur.
- **Dans l’application :** des cumuls en mm par heure et par jour, en barres. Le serveur ne calcule aujourd’hui que des moyennes.

### Accès hors de la maison

**Ne jamais ouvrir les ports 8080 et 1883 sur la box.** La page n’a pas de mot de passe, MQTT n’est pas chiffré, et les mesures peuvent révéler quand la maison est vide.

|  | Par YunoHost (conseillé) | Par VPN |
| --- | --- | --- |
| Accès | une adresse web en HTTPS | activer le VPN, puis l’adresse habituelle |
| Protection | compte YunoHost | seuls les appareils configurés entrent |
| Pour la famille | un compte par personne | à installer sur chaque appareil |
| Exposé sur Internet | la page de connexion | le VPN seulement |

Avec YunoHost, le Pi 4 vérifie le compte, puis va chercher la page sur le Pi 400. Celui-ci n’est jamais joignable directement depuis Internet.

### À décider ou à fournir pour ces ajouts

- [ ] Choisir entre YunoHost et VPN
- [ ] Nom de domaine de YunoHost, et s’il est déjà accessible de l’extérieur
- [ ] Liste des personnes autorisées à voir la page
- [ ] Références du capteur extérieur et du pluviomètre
- [ ] Alimentation dehors : prise ou batterie
