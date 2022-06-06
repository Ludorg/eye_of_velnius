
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
