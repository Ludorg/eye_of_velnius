#!/usr/bin/env python3
"""Publie en MQTT les mesures que le micro:bit envoie par USB ("20.4C 45.0%")."""
import glob
import os
import re
import time

LIGNE = re.compile(r'(-?\d+\.\d)C(?: (\d+\.\d)%)?')
PORTS = '/dev/serial/by-id/usb-ARM__BBC_micro:bit*'


def analyser(ligne):
    m = LIGNE.fullmatch(ligne.strip())
    if not m:
        return {}
    mesures = {'temperature': m[1]}
    if m[2]:
        mesures['humidite'] = m[2]
    return mesures


def main():
    import paho.mqtt.client as mqtt
    import serial

    nom = os.environ['MQTT_USER']
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.username_pw_set(nom, os.environ['MQTT_PASS'])
    client.connect_async(os.environ.get('MQTT_HOST', '127.0.0.1'))
    client.loop_start()
    erreur = None
    while True:
        try:
            ports = glob.glob(PORTS)
            if not ports:
                raise OSError('micro:bit non branche')
            with serial.Serial(ports[0], 115200, timeout=30) as port:
                print('micro:bit connecte', flush=True)
                erreur = None
                while True:
                    brut = port.readline()
                    if not brut:
                        raise OSError('aucune mesure depuis 30 s')
                    for g, v in analyser(brut.decode('ascii', 'replace')).items():
                        if client.is_connected():  # pas de vieilles mesures en file
                            client.publish(f'capteurs/{nom}/{g}', v)
        except OSError as e:  # serial.SerialException en fait partie
            if str(e) != erreur:  # chaque nouvelle cause est signalee une fois
                erreur = str(e)
                print('attente :', erreur, flush=True)
            time.sleep(5)


if __name__ == '__main__':
    main()
