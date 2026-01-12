#include <WiFi.h>
#include <HTTPClient.h>
#include "DHT.h"

// =====================
// KONFIGURASI
// =====================
#define DHTPIN 4        // GPIO untuk DHT11
#define DHTTYPE DHT11

const char* ssid = "Infinix DND";
const char* password = "DND12345";

// URL API Flask
const char* serverURL = "https://d3nd1rh.pythonanywhere.com/api/post/data";

DHT dht(DHTPIN, DHTTYPE);

// =====================
void setup() {
  Serial.begin(115200);
  dht.begin();

  WiFi.begin(ssid, password);
  Serial.print("Menghubungkan WiFi");

  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }

  Serial.println("\nWiFi Terhubung!");
  Serial.println(WiFi.localIP());
}

// =====================
void loop() {
  if (WiFi.status() == WL_CONNECTED) {

    float suhu = dht.readTemperature();     // Celcius
    float kelembapan = dht.readHumidity();  // %

    if (isnan(suhu) || isnan(kelembapan)) {
      Serial.println("Gagal membaca DHT11");
      delay(2000);
      return;
    }

    // =====================
    // BUAT JSON
    // =====================
    String jsonData = "{";
    jsonData += "\"device\":\"device1\",";
    jsonData += "\"suhu\":" + String(suhu) + ",";
    jsonData += "\"kelembapan\":" + String(kelembapan);
    jsonData += "}";

    HTTPClient http;
    http.begin(serverURL);
    http.addHeader("Content-Type", "application/json");

    int httpResponseCode = http.POST(jsonData);

    Serial.print("HTTP Response: ");
    Serial.println(httpResponseCode);

    if (httpResponseCode > 0) {
      String response = http.getString();
      Serial.println("Response: " + response);
    }

    http.end();
  }

  delay(5000); // kirim data tiap 5 detik
}
