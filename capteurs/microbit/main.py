# Affiche la temperature, et l'humidite si un capteur I2C est branche.
# Capteurs reconnus sur pin19 (SCL) / pin20 (SDA) : AHT20, SHT30/31/35.
# Sans capteur : temperature de la puce du micro:bit, sans humidite.
from machine import mem32
from microbit import (Image, accelerometer, button_a, button_b, display, i2c,
                      running_time, sleep, temperature)

# Correction en degres de la puce, souvent un peu plus chaude que la piece.
CORRECTION = 0

# Options (True = active, False = desactive)
DEMARRAGE_CONTINU = False    # True : defile sans arret jusqu'a l'appui sur B
ROTATION_AUTO = True         # le texte suit l'orientation de la carte
DETECTION_MOUVEMENT = True   # bouger la carte agit comme le bouton A
TEMOIN = True                # une LED clignote quand l'affichage est eteint

SEUIL_MOUVEMENT = 200        # en milli-g ; plus petit = plus sensible
PERIODE_TEMOIN = 10000       # en ms
PASSAGES = 3                 # nombre de defilements avant extinction
DELAI = 130                  # vitesse du defilement, en ms par colonne

AHT20 = 0x38
SHT3X = (0x44, 0x45)

# Registres du capteur de temperature de la puce nRF52833
TEMP_START = 0x4000C000
TEMP_STOP = 0x4000C004
TEMP_PRET = 0x4000C100
TEMP_VALEUR = 0x4000C508
MESURES = 40


def lire_puce():
    """Moyenne de mesures au quart de degre (temperature() arrondit a 1 degre)."""
    total = 0
    for _ in range(MESURES):
        mem32[TEMP_PRET] = 0
        mem32[TEMP_START] = 1
        sleep(5)  # une mesure prend environ 36 microsecondes
        if not mem32[TEMP_PRET]:
            return temperature()
        v = mem32[TEMP_VALEUR] & 0xFFFFFFFF
        mem32[TEMP_STOP] = 1
        total += v - 0x100000000 if v & 0x80000000 else v
    return total / MESURES / 4


def lire_aht20():
    i2c.write(AHT20, b'\xbe\x08\x00')
    sleep(10)
    i2c.write(AHT20, b'\xac\x33\x00')
    sleep(100)
    d = i2c.read(AHT20, 6)
    if d[0] & 0x80:
        raise OSError('capteur occupe')
    hum = (d[1] << 12) | (d[2] << 4) | (d[3] >> 4)
    temp = ((d[3] & 0x0F) << 16) | (d[4] << 8) | d[5]
    return temp * 200 / 1048576 - 50, hum * 100 / 1048576


def lire_sht3x(adresse):
    i2c.write(adresse, b'\x24\x00')
    sleep(20)
    d = i2c.read(adresse, 6)
    temp = (d[0] << 8) | d[1]
    hum = (d[3] << 8) | d[4]
    return temp * 175 / 65535 - 45, hum * 100 / 65535


def mesurer():
    """Renvoie (temperature, humidite) ; humidite = None si indisponible."""
    try:
        presents = i2c.scan()
        if AHT20 in presents:
            return lire_aht20()
        for adresse in SHT3X:
            if adresse in presents:
                return lire_sht3x(adresse)
    except OSError:
        pass  # capteur absent ou debranche : on utilise la puce
    return lire_puce() + CORRECTION, None


# Affichage : le texte passe PASSAGES fois au demarrage, puis s'eteint. A ou
# un mouvement relance PASSAGES defilements, B eteint tout de suite.
CONTINU, TEMPORAIRE, ETEINT = 0, 1, 2

bas = (0, 1)  # direction du bas du texte sur la grille (x, y)
repere = list(accelerometer.get_values())


def lire_accelerometre():
    """Met a jour l'orientation ; renvoie True si la carte bouge."""
    global bas
    v = accelerometer.get_values()
    x, y = v[0], v[1]
    # A plat ou en diagonale, on garde l'orientation precedente.
    if ROTATION_AUTO and max(abs(x), abs(y)) > 400:
        if abs(x) > abs(y) + 200:
            bas = (1 if x > 0 else -1, 0)
        elif abs(y) > abs(x) + 200:
            bas = (0, 1 if y > 0 else -1)
    ecart = 0
    for i in range(3):
        d = v[i] - repere[i]
        ecart += abs(d)
        repere[i] += d / 16  # le repere suit lentement la position
    return DETECTION_MOUVEMENT and ecart > SEUIL_MOUVEMENT


def en_colonnes(texte):
    """Transforme le texte en colonnes de 5 pixels."""
    resultat = []
    for c in texte:
        if c == ' ':
            resultat += [(0,) * 5] * 2
            continue
        image = Image(c)
        for x in range(5):
            colonne = tuple(image.get_pixel(x, y) for y in range(5))
            if any(colonne):
                resultat.append(colonne)
        resultat.append((0,) * 5)
    return resultat


def dessiner(etape):
    """Dessine une etape du defilement, tournee selon l'orientation."""
    bx, by = bas
    for cx in range(5):
        n = etape - 4 + cx
        colonne = colonnes[n] if 0 <= n < len(colonnes) else (0,) * 5
        for cy in range(5):
            x = 2 + (cx - 2) * by + (cy - 2) * bx
            y = 2 - (cx - 2) * bx + (cy - 2) * by
            display.set_pixel(x, y, 9 if colonne[cy] else 0)


def mesurer_texte():
    temp, hum = mesurer()
    texte = '{:.1f}C'.format(temp)
    if hum is not None:
        texte += ' {:.1f}%'.format(hum)
    print(texte)  # port serie (115200 bauds), meme quand l'affichage est eteint
    return texte


def nouveau_passage():
    global colonnes, etapes, etape, debut
    colonnes = en_colonnes(mesurer_texte())
    etapes = len(colonnes) + 4
    etape = -1
    debut = running_time()


mode = CONTINU if DEMARRAGE_CONTINU else TEMPORAIRE
restants = PASSAGES
silence = prochaine_mesure = prochain_temoin = 0
nouveau_passage()

while True:
    bouge = lire_accelerometre()
    t = running_time()

    if button_b.was_pressed():
        button_a.was_pressed()  # oublie un appui simultane sur A
        mode = ETEINT
        display.clear()
        silence = t + 2000  # appuyer sur B fait bouger la carte
        prochaine_mesure = t
        prochain_temoin = t + PERIODE_TEMOIN
    elif (button_a.was_pressed() and mode != CONTINU
          or bouge and mode == ETEINT and t > silence):
        mode = TEMPORAIRE
        restants = PASSAGES
        nouveau_passage()
        t = debut

    if mode == ETEINT:
        if t >= prochaine_mesure:
            mesurer_texte()
            prochaine_mesure = t + 4000
        if TEMOIN and t >= prochain_temoin:
            display.set_pixel(2, 2, 3)
            sleep(100)
            display.clear()
            prochain_temoin = t + PERIODE_TEMOIN
    else:
        ecoule = t - debut
        pause = 1000 if mode == CONTINU else 300
        if ecoule >= etapes * DELAI + pause:
            if mode == TEMPORAIRE:
                restants -= 1
            if restants > 0:
                nouveau_passage()
            else:
                mode = ETEINT
                display.clear()
                prochaine_mesure = t + 4000
                prochain_temoin = t + PERIODE_TEMOIN
        else:
            n = min(ecoule // DELAI, etapes)
            if n != etape:
                etape = n
                dessiner(etape)
    sleep(20)
