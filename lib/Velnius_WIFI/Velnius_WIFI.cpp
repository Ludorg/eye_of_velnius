#include <WiFi.h>

// To disable change tracking:
// git update-index --assume-unchanged WIFI_Config.h
// To resume change tracking:
// git update-index --no-assume-unchanged
#include "WIFI_Config.h"

void WIFI_setup()
{
    Serial.begin(9600);
    const char *ssid = WIFI_SSID;
    const char *password = WIFI_PASSWD;
    WiFi.begin(ssid, password);

    while (WiFi.status() != WL_CONNECTED)
    {
        delay(500);
        Serial.println("Connecting to WiFi..");
    }

    Serial.println("Connected to the WiFi network");
    // Print local IP address and start web server
    Serial.println("");
    Serial.println("WiFi connected.");
    Serial.println("IP address: ");
    Serial.println(WiFi.localIP());
    delay(1000);
}
