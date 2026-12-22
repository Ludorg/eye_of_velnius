# Eye of Velnius : dossier de conception

22 décembre 2026

Eye of Velnius relève la température et l’humidité des pièces, les conserve et les affiche dans une page web, sans passer par Internet. Ce dossier décrit les logiciels ; les branchements et réglages sont dans [Capteurs maison : paramètres et câblage](cablage-et-parametres.md).

## Vue d’ensemble

![Architecture : micro:bit, DHT11 et ESP32 publient vers Mosquitto, puis serveur.py stocke dans SQLite et fournit la page web](images/architecture.png)

Une seule convention relie tout : chaque capteur publie **un nombre** sur un sujet `capteurs/<nom>/<grandeur>`, par exemple `capteurs/salon/temperature` avec la valeur `21.4`. Le serveur ignore donc le matériel utilisé, et un nouveau type de capteur s’ajoute sans changer son code.

La date d’une mesure est celle de sa réception par le serveur. Les capteurs n’ont ainsi pas besoin d’horloge.

## Logiciels des capteurs

Trois chaînes de mesure existent, car chaque matériel a ses contraintes. Elles aboutissent toutes au même format de message.

### micro:bit V2 : mesurer et afficher

Le programme `main.py` est une boucle qui tourne toutes les 20 ms environ. Elle lit les boutons et l’accéléromètre, fait avancer le texte, et lance une mesure à chaque passage du texte ou toutes les 4 s écran éteint.

- **Température plus fine.** La fonction standard arrondit au degré. Le programme lit directement le capteur interne de la puce, gradué au quart de degré, et fait la moyenne de 40 lectures.
- **Humidité.** La carte n’a pas de capteur d’humidité. Le programme reconnaît un AHT20 ou un SHT3x s’il est branché, sinon il n’envoie que la température.
- **Trois états d’affichage** : continu, temporaire (3 passages) ou éteint. A ou un mouvement relance l’affichage, B l’éteint.
- **Orientation.** Le texte est converti en colonnes de points, puis dessiné point par point selon le côté qui est en bas.
- **La mesure continue écran éteint** : le texte, par exemple `20.4C`, part toujours sur la liaison USB.

La température est celle de la puce, souvent un peu plus chaude que la pièce. Le réglage `CORRECTION`, à 0 aujourd’hui, permet de compenser.

Le micro:bit n’a pas de Wi-Fi. Sur le Pi, `passerelle_microbit.py` lit donc ces lignes et les publie en MQTT. Elle retrouve la carte par son nom USB et se reconnecte seule après un débranchement ou 30 s de silence.

### DHT11 relié à un Raspberry Pi

Le DHT11 communique par impulsions de quelques dizaines de microsecondes, trop brèves pour être lues de façon fiable en Python. C’est le pilote du noyau Linux qui les décode et présente le résultat dans de simples fichiers.

`passerelle_dht11.py` lit ces fichiers toutes les 10 s et publie les valeurs. Les lectures ratées sont fréquentes avec ce composant : le programme fait jusqu’à 5 essais, espacés de 2 s, et n’envoie rien plutôt qu’une valeur fausse.

### ESP32 et DHT11 : capteur Wi-Fi autonome

Aucun programme n’est écrit à la main. Le fichier `base.yaml` décrit la carte, le Wi-Fi, le capteur sur GPIO 4 et les sujets MQTT ; ESPHome en génère le programme.

- La mesure et l’envoi ont lieu toutes les 10 s, sans passerelle.
- Les mots de passe sont à part, dans `secrets.yaml`.
- La mise à jour par Wi-Fi est protégée par mot de passe ; essayée sur la carte de la cuisine, elle a pris 10 s.
- Chaque pièce a son petit fichier, avec son nom et son mot de passe MQTT ; tout le reste est commun.

### Règle commune : pas de mesures périmées

Les passerelles n’envoient rien quand le courtier est injoignable, au lieu d’accumuler des valeurs qui seraient ensuite mal datées. Une coupure laisse donc un trou dans la courbe.

## Logiciel serveur

Le serveur tient en deux fichiers : `serveur.py` (238 lignes) reçoit, stocke et répond ; `page.html` affiche. Un seul programme suffit pour une maison, et il y a moins à installer et à surveiller.

### Réception

1. Le serveur s’abonne à `capteurs/#`, c’est-à-dire à tous les capteurs.
2. Il vérifie le nom du sujet et que la valeur est un vrai nombre ; le reste est ignoré.
3. Un nouveau capteur est enregistré automatiquement, dans la limite de 100 séries. Une série est un couple capteur et grandeur.
4. La valeur devient la « dernière mesure » et s’ajoute à la moyenne en cours.
5. Toutes les 10 s, les moyennes terminées sont écrites ensemble dans la base.

La durée de 10 s est le réglage `ENREGISTREMENT_S`. À l’arrêt du service, les moyennes en attente sont enregistrées.

### Stockage

| Table | Contenu | Usage |
| --- | --- | --- |
| `series` | capteur, grandeur, numéro | éviter de répéter les noms à chaque mesure |
| `mesures` | série, date, moyenne | vues de 1 heure à 7 jours |
| `heures` | série, heure, moyenne, minimum, maximum | vues de 30 jours à 2 ans |

La table `heures` a été ajoutée après un essai : la vue d’un an demandait environ 5 s par calcul direct, contre 0,01 s avec le résumé. L’historique est limité à deux ans : chaque heure, le serveur efface définitivement les mesures et les résumés plus anciens, avec un jour de marge.

### Données envoyées à la page

| Adresse | Réponse |
| --- | --- |
| `/` | la page web |
| `/api/dernieres` | la dernière valeur de chaque capteur |
| `/api/historique?heures=24` | courbes, moyenne, minimum et maximum de la période |
| `/api/historique?heures=24&comparer=1` | idem, avec la même période 365 jours plus tôt |

Le serveur regroupe les points selon la période, pour en envoyer quelques centaines par courbe au lieu de millions :

| Vue | Un point représente |
| --- | --- |
| 1 heure | 10 s |
| 24 heures | 3 min 30 s |
| 7 jours | environ 25 min |
| 30 jours | 1 h |
| 3 mois | 5 h |
| 1 an | 21 h |
| 2 ans | 43 h |

La moyenne affichée est celle de ces points : chaque durée compte autant, même si la fréquence d’enregistrement a changé entre-temps.

### Page web

La page est un fichier unique, sans bibliothèque extérieure. Elle fonctionne donc sans Internet et n’envoie rien à des tiers.

- **Trois vues** : une courbe par pièce, toutes les pièces ensemble, ou comparaison à l’an dernier.
- **Actualisation** : dernières valeurs toutes les 10 s ; courbes toutes les 10 s en vue 1 heure, chaque minute en vue 24 heures, toutes les 10 min au-delà.
- **Voyant par capteur** : vert en marche ; orange si une valeur est suspecte, si une mesure manque ou après 3 min sans mesure ; rouge après 20 min ; gris si le serveur est injoignable.
- **Valeurs suspectes** : signalées si elles s’écartent de la médiane des autres pièces de plus de 6 °C ou de 15 points d’humidité, ou si elles sortent de 0 à 45 °C ou de 10 à 95 %. Il faut au moins deux autres pièces pour comparer. Ces mesures restent enregistrées et comptent dans les moyennes. Les seuils sont dans `DOUTE`, et les capteurs extérieurs, à ne pas comparer, dans `DEHORS`.
- **Lisibilité** : une couleur fixe par capteur, un tableau sous chaque graphique, un thème clair ou sombre selon l’appareil.
- **Vue mémorisée dans l’adresse** : un favori rouvre la même période.

### Installation et service

`installer.sh` installe tout et peut être relancé sans perdre les comptes ni les mesures. `ajouter_capteur.sh` crée le compte d’un capteur. Le système démarre les programmes avec le Pi et les relance 5 s après une panne.

## Comprendre la partie web

Le serveur envoie des nombres, et c’est le navigateur qui dessine. Le Pi 400 a donc peu de travail, même si plusieurs appareils regardent la page.

### Ce qui se passe à l’ouverture

1. Le navigateur demande `/` au Pi 400, sur le port 8080. Il reçoit `page.html`, environ 21 Ko.
2. Il lit ce fichier, affiche la structure, puis lance le programme JavaScript qu’il contient.
3. Ce programme demande `/api/dernieres` et reçoit la dernière valeur de chaque capteur, environ 1 Ko.
4. Il demande `/api/historique?heures=24` et reçoit les points des courbes, environ 36 Ko.
5. Il construit les tuiles, choisit la couleur des voyants et trace les courbes.
6. Il redemande ensuite les données à intervalle régulier, puis redessine les tuiles et les courbes sans recharger la page.

Mesuré sur le Pi 400 le 22 décembre 2026, avec moins d’un jour d’historique : 4 ms pour les dernières valeurs, environ 60 ms pour la vue 24 heures.

### Le rôle de chaque langage

| Langage | Rôle | Exemple dans la page |
| --- | --- | --- |
| HTML | la structure | le titre, la zone des tuiles, les boutons |
| CSS | l’apparence | les couleurs, la grille des tuiles, le thème sombre |
| JavaScript | le comportement | demander les données, réagir aux boutons, juger les valeurs suspectes |
| SVG | le dessin | les courbes, les axes, le symbole de Velnius |

Tout est dans le même fichier : rien à télécharger ailleurs, et rien à compiler.

### Un programme JavaScript dans la page

Malgré son nom, `page.html` est surtout un programme : le JavaScript occupe environ 60 % du fichier, entre les balises `<script>` et `</script>`. Le fichier est organisé ainsi :

```html
<style> … couleurs et disposition … </style>
<div id="tuiles"></div>    <!-- vide au départ -->
<div id="courbes"></div>   <!-- vide au départ -->
<script> … le programme qui les remplit … </script>
```

Les zones `tuiles` et `courbes` sont vides dans le fichier. C’est le programme qui les remplit, une fois les données reçues.

Deux programmes travaillent donc ensemble, sur deux machines :

| | `serveur.py` | JavaScript de `page.html` |
| --- | --- | --- |
| Langage | Python | JavaScript |
| Où il est rangé | sur le Pi 400 | sur le Pi 400 |
| Où il s’exécute | sur le Pi 400, en permanence | dans le navigateur du PC ou du téléphone |
| Quand il s’arrête | avec le Pi | quand on ferme la page |
| Son travail | recevoir, enregistrer, calculer les moyennes | demander, afficher, dessiner |

Fermer la page n’arrête donc pas l’enregistrement des mesures.

### Les fonctions principales du programme

| Fonction | Ce qu’elle fait |
| --- | --- |
| `lire` | demande une adresse au serveur et décode la réponse |
| `dernieres` | récupère les dernières valeurs, puis met les tuiles à jour |
| `chercherSuspects` | compare chaque valeur à celles des autres pièces |
| `etatCapteur` | choisit le voyant : vert, orange, rouge ou gris |
| `tuiles` | construit une tuile par pièce |
| `historique` | récupère les points de la période choisie |
| `dessiner`, `carte`, `courbe` | construisent les graphiques |
| `choisir` | réagit aux boutons de période et d’affichage |

La demande au serveur tient en deux lignes, simplifiées ici :

```javascript
const reponse = await fetch('api/dernieres');  // demander au Pi 400, et attendre
const donnees = await reponse.json();          // transformer le texte en données
```

Et l’actualisation automatique en une :

```javascript
setInterval(dernieres, 10000);  // relancer « dernieres » toutes les 10 000 ms, soit 10 s
```

### Exemple : un clic sur « 7 jours »

1. Le navigateur signale le clic au programme, qui appelle `choisir`.
2. `choisir` retient la période de 168 heures, met le bouton en évidence et note ce choix dans l’adresse de la page.
3. `historique` demande `/api/historique?heures=168` au Pi 400.
4. `serveur.py` lit la base, regroupe les mesures et renvoie les points et les moyennes.
5. `dessiner` remplace les anciennes courbes par les nouvelles, et `tuiles` affiche les moyennes sur 7 jours.

### Le format des échanges

Les données voyagent en JSON, un format texte lisible par un humain comme par un programme. Voici une mesure telle que la page la reçoit :

```json
{"capteur": "salon", "grandeur": "temperature", "id": 2, "ts": 1797958159, "valeur": 16.6}
```

`ts` est la date, en secondes depuis le 1er janvier 1970. La réponse contient aussi l’heure du serveur : l’âge d’une mesure reste donc juste même si le téléphone n’est pas à l’heure.

### Comment une courbe est dessinée

- **Échelle :** la page cherche la plus petite et la plus grande valeur, puis choisit des graduations rondes. Pour une même grandeur, toutes les pièces partagent la même échelle, pour rester comparables.
- **Position :** le temps donne la position horizontale, la valeur la position verticale. Les points sont reliés par un trait.
- **Trous :** si deux points sont trop éloignés dans le temps, le trait s’interrompt, au lieu d’inventer des valeurs.
- **Moyenne :** elle est calculée par le serveur et dessinée en pointillés.

### Le voir soi-même

Sur un ordinateur, avec la page ouverte :

- **Ctrl + U** affiche le fichier tel que le Pi l’envoie, JavaScript compris. Les zones des tuiles et des courbes y sont vides.
- **F12**, puis l’onglet « Réseau », montre les demandes au serveur : une ligne `dernieres` apparaît toutes les 10 s.
- **F12**, puis l’onglet « Éléments » ou « Inspecteur », montre la page après le travail du programme, avec les tuiles remplies.

Ces outils servent à observer : une modification faite là disparaît au rechargement et ne change rien sur le Pi. Pour voir les données brutes, ajouter `/api/dernieres` à l’adresse de la page.

### Où changer quoi

Ces réglages sont dans la partie JavaScript de `page.html` :

| Pour changer | Modifier |
| --- | --- |
| le nom affiché d’une pièce | `PIECES` |
| le nom, l’unité ou l’ordre d’une grandeur | `NOMS` |
| les périodes proposées | `PERIODES` |
| les délais des voyants orange et rouge | `RETARD` et `MUET`, en secondes |
| les seuils des valeurs suspectes | `DOUTE` |
| les capteurs extérieurs, à ne pas comparer | `DEHORS` |

Les couleurs sont au début de la partie CSS, une série pour le thème clair et une pour le thème sombre. Le serveur relit `page.html` à chaque visite : après une modification, il suffit de copier le fichier dans `/opt/capteurs/` et de recharger la page.

### Si le serveur ne répond plus

La page garde les dernières valeurs reçues, affiche « Serveur injoignable » et passe les voyants au gris. Elle continue d’essayer toutes les 10 s et se rétablit seule.

## Technologies utilisées

Toutes sont libres et tournent sur place, sans abonnement ni service en ligne.

| Technologie | Ce que c’est | Pourquoi ici |
| --- | --- | --- |
| **MQTT** | protocole de messages courts : on publie sur un sujet, les abonnés reçoivent | léger, parlé par l’ESP32 comme par le Pi ; capteurs et serveur restent indépendants |
| **Mosquitto** 2.0 | le courtier qui distribue les messages MQTT | petit, fourni par Debian, droits réglables par compte |
| **Python** 3.13 | langage du serveur et des passerelles | lisible, déjà présent sur le Pi, serveur web et SQLite inclus |
| **SQLite** | base de données contenue dans un fichier | aucun serveur de base à gérer, suffisant pour une maison |
| **HTML, JavaScript, SVG** | langages du navigateur ; SVG dessine les courbes | rien à installer sur les appareils |
| **MicroPython** | Python réduit pour microcontrôleurs | programme du micro:bit facile à modifier |
| **ESPHome** 2026.12 | générateur de programmes pour ESP32 à partir d’un fichier de description | Wi-Fi, reconnexion et DHT11 déjà gérés |
| **Pilote dht11** | module du noyau Linux | tient les délais très courts du capteur |
| **systemd** | gestionnaire de services de Linux | démarrage automatique, relance, isolation |
| **nftables** | pare-feu de Linux | limite l’accès au réseau de la maison |

Le Pi 400 fonctionne sous Debian 13. Les programmes sont préparés sur le PC, dans WSL (Linux sous Windows), puis copiés par SSH.

## Sécurité

Le système est conçu pour le réseau de la maison et ne doit pas être ouvert tel quel sur Internet.

- **Pare-feu** : les ports 1883 (MQTT) et 8080 (page) n’acceptent que le réseau local.
- **Comptes** : connexion anonyme refusée. Un capteur ne peut écrire que sous son propre nom, et le serveur ne peut que lire.
- **Services isolés** : ils tournent sans droits d’administrateur, sans accès aux dossiers personnels, avec une mémoire limitée à 200 Mo.
- **Mots de passe** : générés au hasard pour MQTT, rangés dans des fichiers à accès restreint.

Deux points à connaître : la page n’a pas de mot de passe, donc tout appareil du réseau peut la lire ; les échanges MQTT et HTTP ne sont pas chiffrés.

## Tests

Onze tests automatiques couvrent la lecture des lignes du micro:bit, les moyennes, le résumé horaire, la comparaison à l’an dernier, l’effacement après deux ans, le refus des données invalides, la limite de séries, le redémarrage et les réponses web. Ils se lancent sans matériel :

```bash
cd serveur && python3 -m unittest -q test_capteurs
```

L’affichage du micro:bit et les capteurs réels ont été contrôlés à la main, pas par ces tests.

## Limites connues

- **La base prendra de la place.** Avec les 9 séries des 5 pièces prévues, elle devrait se stabiliser au bout de deux ans autour de 2,3 Go (estimation sur données simulées).
- **Pas de sauvegarde.** Si la carte mémoire du Pi lâche, l’historique est perdu.
- **Un seul serveur.** Pi 400 éteint, rien n’est enregistré.
- **Précision du DHT11.** C’est un capteur d’entrée de gamme : il montre les tendances, pas une valeur de référence.
- **Adresse du Pi.** Elle est inscrite dans l’ESP32 et doit rester fixe ; la réservation dans la box reste à faire.
