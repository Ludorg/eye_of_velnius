import json, tempfile, threading, unittest, urllib.error, urllib.request
from pathlib import Path
from passerelle_microbit import analyser
from serveur import Stockage, creer_web

T = 1_800_000_000 // 60 * 60

class Tests(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory(); self.f = Path(self.d.name) / 'm.db'
        self.s = Stockage(self.f)
    def tearDown(self):
        self.s.db.close(); self.d.cleanup()

    def test_microbit(self):
        self.assertEqual(analyser('20.4C\r\n'), {'temperature': '20.4'})
        self.assertEqual(analyser('-2.5C 45.0%'), {'temperature': '-2.5', 'humidite': '45.0'})
        for l in ('', '0.4', '20.4C 45', 'MPY: soft reboot', "20.4C'"):
            self.assertEqual(analyser(l), {})

    def test_moyenne_et_minute_en_cours(self):
        for i, v in ((0, 20), (30, 22), (60, 30)):
            self.assertTrue(self.s.ajouter('capteurs/a/temperature', str(v), T + i))
        self.s.enregistrer(maintenant=T + 70)
        self.assertEqual(self.s.historique(1, T + 70)['series'][0]['points'], [[T, 21.0]])
        self.s.enregistrer(tout=True)
        self.assertEqual(len(self.s.historique(1, T + 70)['series'][0]['points']), 2)

    def test_pas_de_10_s(self):
        s = Stockage(':memory:', 10)
        for i in range(0, 40, 5):
            s.ajouter('capteurs/a/t', str(i), T + i)
        s.enregistrer(maintenant=T + 35)
        h = s.historique(1, T + 35)
        self.assertEqual((h['pas'], h['series'][0]['points']), (10, [[T, 2.5], [T + 10, 12.5], [T + 20, 22.5]]))
        self.assertEqual(s.historique(24, T + 35)['pas'], 210)
        s.db.close()

    def test_moyenne_de_la_periode(self):
        self.s.ajouter('capteurs/a/t', '100', T - 7200)
        for i, v in ((0, 10), (60, 20), (120, 30)):
            self.s.ajouter('capteurs/a/t', str(v), T + i)
        self.s.enregistrer(tout=True)
        self.assertEqual(self.s.historique(1, T + 180)['series'][0]['moyenne'], 20)
        self.assertGreater(self.s.historique(24, T + 180)['series'][0]['moyenne'], 20)

    def test_comparaison_an_dernier(self):
        an = 365 * 86400
        for ts, v in ((T, 20), (T - an, 15), (T - an + 60, 17), (T - 2 * an, 99)):
            self.s.ajouter('capteurs/a/t', str(v), ts)
        self.s.ajouter('capteurs/b/t', '7', T - an)
        self.s.enregistrer(tout=True)
        a, b = self.s.historique(24, T + 120, comparer=True)['series']
        self.assertEqual((a['moyenne'], a['avant']['moyenne']), (20, 16))
        self.assertLessEqual(abs(a['avant']['points'][0][0] - T), 180)  # date ramenee a cette annee
        self.assertEqual((b['points'], b['avant']['moyenne']), ([], 7))
        self.assertIsNone(self.s.historique(24, T + 120)['series'][0]['avant'])

    def test_resume_horaire(self):
        for i in range(0, 7200, 60):
            self.s.ajouter('capteurs/a/t', str(i // 60), T // 3600 * 3600 + i)
        self.s.enregistrer(tout=True)
        attendu = [(29.5, 0, 59), (89.5, 60, 119)]
        lire = lambda db: db.execute('SELECT valeur, mini, maxi FROM heures ORDER BY ts').fetchall()
        self.assertEqual(lire(self.s.db), attendu)
        x = self.s.historique(8760, T + 7200)['series'][0]
        self.assertEqual((x['min'], x['max'], x['moyenne']), (0, 119, 59.5))
        with self.s.db: self.s.db.execute('DELETE FROM heures')  # base d'avant le resume
        s2 = Stockage(self.f); self.assertEqual(lire(s2.db), attendu); s2.db.close()

    def test_conservation_deux_ans(self):
        s = Stockage(':memory:')
        t, jour = 1_800_000_000, 86400
        for age in (740, 732, 730, 366, 0):
            s.ajouter('capteurs/salon/temperature', str(age), t - age * jour)
        s.enregistrer(tout=True)
        self.assertEqual(s.purger(t), 4)  # 2 jours trop vieux, dans 2 tables
        for table in ('mesures', 'heures'):
            self.assertEqual([v for v, in s.db.execute(
                f'SELECT valeur FROM {table} ORDER BY ts')], [730, 366, 0])
        self.assertEqual(s.purger(t), 0)

    def test_refus(self):
        for sujet, v in (('capteurs/a/t', 'nan'), ('capteurs/a/t', 'inf'), ('capteurs/a/t', 'abc'),
                         ('capteurs/<b>/t', '1'), ('capteurs/a', '1'), ('autre/a/t', '1'), ('capteurs/a/t/x', '1')):
            self.assertFalse(self.s.ajouter(sujet, v))
        self.assertEqual(self.s.lire_dernieres(), [])

    def test_limite_series(self):
        r = [self.s.ajouter(f'capteurs/c{i}/t', '1', T) for i in range(101)]
        self.assertEqual(sum(r), 100)

    def test_redemarrage(self):
        self.s.ajouter('capteurs/a/t', '5', T); self.s.enregistrer(tout=True)
        s2 = Stockage(self.f)
        self.assertEqual(s2.lire_dernieres()[0]['valeur'], 5)
        s2.db.close()

    def test_web(self):
        self.s.ajouter('capteurs/a/t', '5')
        w = creer_web(self.s, 0); threading.Thread(target=w.serve_forever, daemon=True).start()
        u = f'http://127.0.0.1:{w.server_port}'
        self.assertEqual(json.load(urllib.request.urlopen(u + '/api/dernieres'))['mesures'][0]['valeur'], 5)
        self.assertIn(b'Eye of Velnius', urllib.request.urlopen(u).read())
        for chemin, code in (('/api/historique?heures=x', 400), ('/../serveur.py', 404)):
            with self.assertRaises(urllib.error.HTTPError) as e: urllib.request.urlopen(u + chemin)
            self.assertEqual(e.exception.code, code)
        w.shutdown(); w.server_close()

if __name__ == '__main__': unittest.main()
