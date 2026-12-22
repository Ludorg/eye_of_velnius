#!/usr/bin/env python3
"""Recoit les mesures en MQTT, les stocke dans SQLite et les affiche en web.

Sujet MQTT : capteurs/<capteur>/<grandeur>, contenu : un nombre.
Exemple    : capteurs/salon/temperature  21.4
Une moyenne est enregistree toutes les ENREGISTREMENT_S secondes (60 par
defaut) pour chaque capteur et grandeur.
"""
import json
import math
import os
import re
import signal
import sqlite3
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

SUJET = re.compile(r'capteurs/([a-z0-9_-]{1,32})/([a-z0-9_-]{1,32})')
SERIES_MAX = 100
POINTS_MAX = 400
AN = 365 * 86400
CONSERVATION = 2 * AN + 86400  # deux ans, et un jour de marge pour les vues
VIDE = {'min': None, 'max': None, 'moyenne': None, 'points': []}
PAGE = Path(__file__).with_name('page.html')


RESUME = ('INSERT OR REPLACE INTO heures '
          'SELECT serie, ts/3600*3600, avg(valeur), min(valeur), max(valeur) '
          'FROM mesures WHERE {} GROUP BY 1, 2')


class Stockage:
    def __init__(self, fichier, pas=60):
        self.pas = pas  # duree d'une moyenne, en secondes
        self.verrou = threading.Lock()
        self.db = sqlite3.connect(fichier, check_same_thread=False)
        self.db.executescript('''
            PRAGMA journal_mode=WAL;
            PRAGMA synchronous=NORMAL;
            CREATE TABLE IF NOT EXISTS series(
                id INTEGER PRIMARY KEY, capteur TEXT, grandeur TEXT,
                UNIQUE(capteur, grandeur));
            CREATE TABLE IF NOT EXISTS mesures(
                serie INTEGER, ts INTEGER, valeur REAL,
                PRIMARY KEY(serie, ts)) WITHOUT ROWID;
            -- resume par heure, pour que les vues longues restent rapides
            CREATE TABLE IF NOT EXISTS heures(
                serie INTEGER, ts INTEGER, valeur REAL, mini REAL, maxi REAL,
                PRIMARY KEY(serie, ts)) WITHOUT ROWID;
        ''')
        if not self.db.execute('SELECT 1 FROM heures LIMIT 1').fetchone():
            with self.db:
                self.db.execute(RESUME.format('1'))
        self.series = {(c, g): i for i, c, g in
                       self.db.execute('SELECT id, capteur, grandeur FROM series')}
        self.dernieres = {}
        for cle, i in self.series.items():
            r = self.db.execute('SELECT ts, valeur FROM mesures WHERE serie=? '
                                'ORDER BY ts DESC LIMIT 1', (i,)).fetchone()
            if r:
                self.dernieres[cle] = r
        self.attente = {}  # (serie, debut) -> [somme, nombre]

    def ajouter(self, sujet, contenu, maintenant=None):
        """Renvoie True si la mesure est acceptee."""
        m = SUJET.fullmatch(sujet)
        try:
            valeur = float(contenu)
        except ValueError:
            return False
        if not m or not math.isfinite(valeur):
            return False
        t = int(maintenant or time.time())
        with self.verrou:
            cle = m.groups()
            if cle not in self.series:
                if len(self.series) >= SERIES_MAX:
                    return False
                with self.db:
                    cur = self.db.execute(
                        'INSERT INTO series(capteur, grandeur) VALUES(?,?)', cle)
                self.series[cle] = cur.lastrowid
            self.dernieres[cle] = (t, valeur)
            cumul = self.attente.setdefault((self.series[cle], t // self.pas * self.pas), [0.0, 0])
            cumul[0] += valeur
            cumul[1] += 1
        return True

    def enregistrer(self, tout=False, maintenant=None):
        """Ecrit les moyennes terminees (toutes si tout=True)."""
        en_cours = int(maintenant or time.time()) // self.pas * self.pas
        with self.verrou:
            pretes = [c for c in self.attente if tout or c[1] < en_cours]
            if not pretes:
                return
            with self.db:
                self.db.executemany(
                    'INSERT OR REPLACE INTO mesures VALUES(?,?,?)',
                    [(s, ts, self.attente[s, ts][0] / self.attente[s, ts][1])
                     for s, ts in pretes])
                self.db.executemany(
                    RESUME.format('serie=? AND ts>=? AND ts<?'),
                    {(s, ts // 3600 * 3600, ts // 3600 * 3600 + 3600)
                     for s, ts in pretes})
            for c in pretes:
                del self.attente[c]

    def purger(self, maintenant=None):
        """Efface definitivement les mesures de plus de deux ans."""
        limite = int(maintenant or time.time()) - CONSERVATION
        with self.verrou, self.db:
            return sum(self.db.execute(
                f'DELETE FROM {table} WHERE serie=? AND ts<?', (i, limite)).rowcount
                for table in ('mesures', 'heures') for i in self.series.values())

    def lire_dernieres(self):
        with self.verrou:
            return [{'capteur': c, 'grandeur': g, 'id': self.series[c, g],
                     'ts': ts, 'valeur': v}
                    for (c, g), (ts, v) in self.dernieres.items()]

    def historique(self, heures, maintenant=None, comparer=False):
        """Series sur la periode ; comparer=True ajoute la meme un an avant."""
        fin = int(maintenant or time.time())
        pas = max(self.pas, heures * 3600 // POINTS_MAX // self.pas * self.pas)
        debut = fin - heures * 3600
        if pas >= 3600:
            pas = pas // 3600 * 3600
            debut = debut // 3600 * 3600
        resultat = []
        with self.verrou:
            for (c, g), i in self.series.items():
                serie = self._periode(i, debut, fin, pas)
                avant = (self._periode(i, debut - AN, fin - AN, pas, AN)
                         if comparer else None)
                if serie or avant:
                    resultat.append({'capteur': c, 'grandeur': g, 'id': i,
                                     **(serie or VIDE), 'avant': avant})
        return {'debut': debut, 'fin': fin, 'pas': pas, 'series': resultat}

    def _periode(self, serie, debut, fin, pas, decalage=0):
        source = (('heures', 'mini', 'maxi') if pas >= 3600
                  else ('mesures', 'valeur', 'valeur'))
        points = self.db.execute(
            'SELECT (ts+?)/?*?, avg(valeur), min({1}), max({2}) FROM {0} '
            'WHERE serie=? AND ts>=? AND ts<=? GROUP BY 1 ORDER BY 1'.format(*source),
            (decalage, pas, pas, serie, debut, fin)).fetchall()
        if not points:
            return None
        return {'min': min(p[2] for p in points),
                'max': max(p[3] for p in points),
                # moyenne des tranches : chaque duree pese pareil,
                # meme si la frequence d'enregistrement a change
                'moyenne': sum(p[1] for p in points) / len(points),
                'points': [[p[0], round(p[1], 2)] for p in points]}


def creer_web(stockage, port):
    class Web(BaseHTTPRequestHandler):
        def do_GET(self):
            url = urlparse(self.path)
            if url.path == '/':
                return self.repondre(PAGE.read_bytes(), 'text/html; charset=utf-8')
            if url.path == '/api/dernieres':
                return self.json({'maintenant': int(time.time()),
                                  'mesures': stockage.lire_dernieres()})
            if url.path == '/api/historique':
                q = parse_qs(url.query)
                try:
                    heures = int(q.get('heures', ['24'])[0])
                except ValueError:
                    return self.send_error(400)
                return self.json(stockage.historique(
                    min(max(heures, 1), 2 * 8760), comparer=q.get('comparer') == ['1']))
            self.send_error(404)

        def json(self, objet):
            self.repondre(json.dumps(objet).encode(), 'application/json')

        def repondre(self, corps, genre):
            self.send_response(200)
            self.send_header('Content-Type', genre)
            self.send_header('Content-Length', str(len(corps)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.end_headers()
            self.wfile.write(corps)

        def log_message(self, *args):
            pass

    Web.timeout = 15
    return ThreadingHTTPServer(('0.0.0.0', port), Web)


def main():
    import paho.mqtt.client as mqtt

    pas = min(max(int(os.environ.get('ENREGISTREMENT_S', '60')), 1), 3600)
    print('enregistrement toutes les', pas, 's', flush=True)
    stockage = Stockage(Path(os.environ.get('STATE_DIRECTORY', '.')) / 'mesures.db', pas)

    def connecte(client, _u, _f, code, _p):
        print('MQTT :', code, flush=True)
        client.subscribe('capteurs/#')

    def message(_c, _u, m):
        if not m.retain:  # une valeur conservee par le courtier est ancienne
            stockage.ajouter(m.topic, m.payload.decode('ascii', 'replace'))

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.username_pw_set(os.environ['MQTT_USER'], os.environ['MQTT_PASS'])
    client.on_connect = connecte
    client.on_message = message
    client.connect_async(os.environ.get('MQTT_HOST', '127.0.0.1'))
    client.loop_start()

    web = creer_web(stockage, int(os.environ.get('HTTP_PORT', '8080')))
    threading.Thread(target=web.serve_forever, daemon=True).start()

    arret = threading.Event()
    for s in (signal.SIGTERM, signal.SIGINT):
        signal.signal(s, lambda *_: arret.set())
    purge = 0
    while not arret.wait(min(pas, 10)):
        stockage.enregistrer()
        if time.monotonic() >= purge:
            stockage.purger()
            purge = time.monotonic() + 3600
    client.loop_stop()
    stockage.enregistrer(tout=True)


if __name__ == '__main__':
    main()
