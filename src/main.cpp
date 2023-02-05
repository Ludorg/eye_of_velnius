#include "Velnius_DHT.h"
#include "Velnius_WIFI.h"


void setup()
{
    WIFI_setup();
    DHT_setup();
}

void loop()
{
    DHT_loop();
}
