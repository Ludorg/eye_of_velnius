
# Eye of Velnius

## Commands to run on Raspberry Pi

Commands adapted from [Installing InfluxDB to the Raspberry Pi](https://pimylifeup.com/raspberry-pi-influxdb/)

```bash
sudo curl -sL https://repos.influxdata.com/influxdb.key | sudo apt-key add -
```

Add line `deb https://repos.influxdata.com/debian bullseye stable` to new file `/etc/apt/sources.list.d/influxdb.list`.

```bash
sudo apt-get update
sudo apt-get install influxdb -y
```

```bash
sudo systemctl stop influxdb
sudo chown -R influxdb /var/lib/influxdb/meta/
sudo chown -R influxdb /var/lib/influxdb/data/
```

```terminal
create database telegraf
create user telegraf with password
```

```bash
sudo systemctl start telegraf
sudo systemctl enable telegraf
```

```bash
wget -q -O - https://packages.grafana.com/gpg.key | sudo apt-key add -
echo "deb https://packages.grafana.com/oss/deb stable main" | sudo tee /etc/apt/sources.list.d/grafana.list
sudo apt-get update
sudo apt-get install grafana -y

wget -q -O - https://packages.grafana.com/gpg.key | sudo apt-key add -
echo "deb https://packages.grafana.com/oss/deb stable main" | sudo tee /etc/apt/sources.list.d/grafana.list

sudo systemctl unmask grafana-server.service
sudo systemctl start grafana-server
sudo systemctl enable grafana-server.service

```

```plantuml

node rpi
database db
rpi - db

node "DHT11" as temp
node "ESP32-WROOM-32" as dev

dev <-- temp

node "DHT11" as temp2
node "ESP32-WROOM-32" as dev2

dev2 <-- temp2

node "DHT11" as temp3
node "ESP32-WROOM-32" as dev3
node "Rain Jauge" as rain
node "Light Sensor" as light
dev3 <-- temp3
dev3 <-- rain
dev3 <-- light

rpi <-- dev
rpi <-- dev2
rpi <-- dev3



```

## About

[Velnius](https://greyhawkonline.com/greyhawkwiki/Velnius) is the Oeridian god of the Sky and Weather.

## License

[MIT](LICENSE). `lib/Velnius_DHT/Velnius_DHT.cpp` is adapted from the DHT Unified Sensor example written by Tony DiCola for Adafruit Industries, also released under an MIT license.
