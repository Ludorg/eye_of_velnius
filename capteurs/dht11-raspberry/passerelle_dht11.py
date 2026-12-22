#!/usr/bin/env python3
"""Publie en MQTT un DHT11/DHT22 lu par le pilote du noyau.

A activer dans config.txt du Raspberry Pi : dtoverlay=dht11,gpiopin=4
"""
import glob
import os
import time
from pathlib import Path

FICHIERS = {'temperature': 'in_temp_input', 'humidite': 'in_humidityrelative_input'}


def lire(dossier):
    """Renvoie les mesures ; les lectures ratees, frequentes, sont ignorees."""
    mesures = {}
    for grandeur, fichier in FICHIERS.items():
        for _ in range(5):
            try:
                mesures[grandeur] = int((Path(dossier) / fichier).read_text()) / 1000
                break
            except (OSError, ValueError):
                time.sleep(2)
    return mesures


def trouver():
    for d in glob.glob('/sys/bus/iio/devices/iio:device*'):
        if (Path(d) / FICHIERS['humidite']).exists():
            return d
    return None


def main():
    import paho.mqtt.client as mqtt

    nom = os.environ['MQTT_USER']
    periode = max(int(os.environ.get('DHT11_S', '30')), 3)  # limite du capteur
    print('lecture toutes les', periode, 's', flush=True)
    # paho-mqtt 1.x (Debian 12) n'a pas CallbackAPIVersion
    v = getattr(mqtt, 'CallbackAPIVersion', None)
    client = mqtt.Client(v.VERSION2) if v else mqtt.Client()
    client.username_pw_set(nom, os.environ['MQTT_PASS'])
    client.connect_async(os.environ['MQTT_HOST'])
    client.loop_start()
    while True:
        debut = time.monotonic()
        dossier = trouver()
        mesures = lire(dossier) if dossier else {}
        if not mesures:
            print('DHT11 : aucune mesure', flush=True)
        for g, v in mesures.items():
            if client.is_connected():
                client.publish(f'capteurs/{nom}/{g}', v)
        time.sleep(max(1, periode - (time.monotonic() - debut)))


if __name__ == '__main__':
    main()
