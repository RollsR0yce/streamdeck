#include <FastLED.h>

#define LED_PIN 16
#define LED_COUNT 30
#define LED_TYPE WS2812B
#define COLOR_ORDER GRB
CRGB leds[LED_COUNT];

enum RgbMode { MODE_RAINBOW, MODE_RED, MODE_GREEN, MODE_BLUE, MODE_WHITE, MODE_OFF, MODE_CUSTOM };
RgbMode rgbMode = MODE_RAINBOW;
CRGB customColor = CRGB::White;

uint8_t hue = 0;
uint8_t ledSpeed = 10;
unsigned long lastLedUpdate = 0;

const int NUM_SLIDERS = 5;
const int analogInputs[NUM_SLIDERS] = {A0, A1, A2, A3, A10};
int analogSliderValues[NUM_SLIDERS];
bool slidersInitialised = false;

// Potenciometrų filtravimas (žr. readAnalogStable / updateSliderValues)
const int ADC_SAMPLES = 7;       // skaitymų per kanalą (po 1 tuščio)
const int SLIDER_DEADBAND = 6;   // ~0.6 % nuo 0..1023

const int NUM_BUTTONS = 10;
const int buttonPins[NUM_BUTTONS] = {2, 3, 4, 5, 6, 7, 8, 9, 14, 15};
bool buttonState[NUM_BUTTONS];

bool readingColor = false;
String colorBuf = "";

void setup() {
  for (int i = 0; i < NUM_SLIDERS; i++) {
    pinMode(analogInputs[i], INPUT);
  }

  Serial.begin(115200);

  for (int i = 0; i < NUM_BUTTONS; i++) {
    pinMode(buttonPins[i], INPUT_PULLUP);
    buttonState[i] = false;
  }

  FastLED.addLeds<LED_TYPE, LED_PIN, COLOR_ORDER>(leds, LED_COUNT);
  FastLED.setBrightness(150);
}

void loop() {
  readSerialCommands();
  updateSliderValues();
  sendSliderValues();
  checkButtons();
  updateLEDs();
  delay(10);
}

void readSerialCommands() {
  while (Serial.available() > 0) {
    int b = Serial.read();

    if (readingColor) {
      if (b == '\n' || b == '\r') {
        applyColorCommand(colorBuf);
        colorBuf = "";
        readingColor = false;
      } else {
        colorBuf += (char)b;
      }
      continue;
    }

    if (b == 'C') {
      readingColor = true;
      colorBuf = "";
    }
    else if (b >= 1 && b <= 30) {
      ledSpeed = (uint8_t)b;
    }
    else {
      switch ((char)b) {
        case 'R': rgbMode = MODE_RAINBOW; break;
        case 'F': rgbMode = MODE_RED;     break;
        case 'G': rgbMode = MODE_GREEN;   break;
        case 'B': rgbMode = MODE_BLUE;    break;
        case 'W': rgbMode = MODE_WHITE;   break;
        case 'O': rgbMode = MODE_OFF;     break;
      }
    }
  }
}

void applyColorCommand(const String &s) {
  int c1 = s.indexOf(',');
  int c2 = s.indexOf(',', c1 + 1);
  if (c1 == -1 || c2 == -1) return;

  int r = s.substring(0, c1).toInt();
  int g = s.substring(c1 + 1, c2).toInt();
  int b = s.substring(c2 + 1).toInt();

  customColor = CRGB(constrain(r, 0, 255), constrain(g, 0, 255), constrain(b, 0, 255));
  rgbMode = MODE_CUSTOM;
}

void updateLEDs() {
  if (rgbMode == MODE_RAINBOW) {
    unsigned long interval = map(ledSpeed, 1, 30, 120, 5);
    if (millis() - lastLedUpdate >= interval) {
      fill_rainbow(leds, LED_COUNT, hue, 5);
      hue++;
      lastLedUpdate = millis();
      FastLED.show();
    }
    return;
  }

  switch (rgbMode) {
    case MODE_RED:    fill_solid(leds, LED_COUNT, CRGB::Red);   break;
    case MODE_GREEN:  fill_solid(leds, LED_COUNT, CRGB::Green); break;
    case MODE_BLUE:   fill_solid(leds, LED_COUNT, CRGB::Blue);  break;
    case MODE_WHITE:  fill_solid(leds, LED_COUNT, CRGB::White); break;
    case MODE_CUSTOM: fill_solid(leds, LED_COUNT, customColor); break;
    case MODE_OFF:    fill_solid(leds, LED_COUNT, CRGB::Black); break;
    default: break;
  }
  FastLED.show();
}

// Stabilus ADC skaitymas vienam kanalui:
//  1) "tuščias" skaitymas – ADC mėginių kondensatorius po kanalo perjungimo
//     dar laiko ankstesnio potenciometro įtampą (kanalų "šmėklos", kai
//     visi 5 potenciometrai šokinėja kartu);
//  2) ADC_SAMPLES skaitymų, išrūšiuojame ir išmetame didžiausią bei
//     mažiausią (nukerpamas vidurkis) – pašalina pavienius šuolius, kuriuos
//     sukelia LED srovės šuoliai / ilgi laidai.
int readAnalogStable(int pin) {
  analogRead(pin);
  delayMicroseconds(100);

  int s[ADC_SAMPLES];
  for (int i = 0; i < ADC_SAMPLES; i++) {
    s[i] = analogRead(pin);
  }
  for (int i = 1; i < ADC_SAMPLES; i++) {          // insertion sort
    int key = s[i];
    int j = i - 1;
    while (j >= 0 && s[j] > key) { s[j + 1] = s[j]; j--; }
    s[j + 1] = key;
  }
  long sum = 0;
  for (int i = 1; i < ADC_SAMPLES - 1; i++) sum += s[i];
  return (int)(sum / (ADC_SAMPLES - 2));
}

void updateSliderValues() {
  for (int i = 0; i < NUM_SLIDERS; i++) {
    int v = readAnalogStable(analogInputs[i]);
    // Mirties zona (histerezė): reikšmė keičiama tik jei pasikeitė daugiau
    // nei SLIDER_DEADBAND, tad stovintis potenciometras siunčia pastovią
    // reikšmę, o ne +-kelių vienetų virpesius.
    if (!slidersInitialised || abs(v - analogSliderValues[i]) > SLIDER_DEADBAND) {
      analogSliderValues[i] = v;
    }
  }
  slidersInitialised = true;
}

void sendSliderValues() {
  String builtString = "S";
  for (int i = 0; i < NUM_SLIDERS; i++) {
    builtString += String(analogSliderValues[i]);
    if (i < NUM_SLIDERS - 1) {
      builtString += "|";
    }
  }
  Serial.println(builtString);
}

void checkButtons() {
  for (int i = 0; i < NUM_BUTTONS; i++) {
    bool isPressed = (digitalRead(buttonPins[i]) == LOW);
    if (isPressed && !buttonState[i]) {
      buttonState[i] = true;
      Serial.println("B" + String(i));
    } else if (!isPressed && buttonState[i]) {
      buttonState[i] = false;
    }
  }
}
