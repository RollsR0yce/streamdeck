# Stream Deck Controller

Open source Windows app and Arduino firmware for a DIY stream deck with 10 keys, 5 knobs and RGB LEDs.

## Download

**Option 1: the .exe**

Get `StreamDeck.exe` from the [latest release](https://github.com/RollsR0yce/streamdeck/releases/latest) and run it. It isn't digitally signed, so Windows may show "Windows protected your PC": press **More info → Run anyway**.

**Option 2: run it from the source code (no .exe)**

1. Install [Python](https://www.python.org/downloads/) (3.10 or newer) and tick **Add python.exe to PATH**.
2. On this page press **Code → Download ZIP** and unzip it somewhere you'll keep it.
3. Double-click **Stream Deck Controller.bat**.

The first start downloads the libraries listed in `requirements.txt` and puts a **Stream Deck Controller** shortcut on your desktop.

## What the app does

- Keys: open programs, send keyboard shortcuts, media and system actions
- Knobs: master volume, microphone, per-app volume, screen brightness
- RGB modes, profiles, tray icon, several languages

## What it accesses

- The Arduino over USB (serial, 115200 baud)
- `api.github.com`, only to check whether a newer release exists. It does not download or install anything by itself.
- Settings, profiles and a log file in `%APPDATA%\StreamDeckController\`
- The Windows "Run" registry key, only if you turn on "start with Windows"

## Antivirus warnings

The `.exe` is an unsigned Python program packed with PyInstaller, and some antivirus engines flag such files. In our tests even an empty program packed this way was flagged. You don't have to trust the download: read the code, run it from source (option 2), or build the `.exe` yourself.

## Hardware and firmware

Board: Arduino Pro Micro (ATmega32U4). Library: [FastLED](https://github.com/FastLED/FastLED).

Sketch: `firmware/StreamDeck_Firmware`.

| Part | Arduino pins |
|---|---|
| Keys 1-10 | 2, 3, 4, 5, 6, 7, 8, 9, 14, 15 |
| Knobs 1-5 | A0, A1, A2, A3, A10 |
| LED data | pin 16, 30 LEDs |

Keys connect between the pin and GND. In the Arduino IDE select **Arduino Micro** and upload.

## Build the .exe

Needs Python 3.11.

```
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

The result is `dist\StreamDeck.exe`. The build is pinned to PyInstaller 5.13.2 because newer versions got many more antivirus false positives in our tests. The script's last step closes any running `StreamDeck.exe`; add `-SkipSmokeTest` to skip it.

## Serial protocol

| Direction | Message | Meaning |
|---|---|---|
| Board → PC | `B0` ... `B9` | key pressed |
| Board → PC | `S512\|0\|1023\|300\|700` | the 5 knob values, 0-1023 |
| PC → Board | `R` `F` `G` `B` `W` `O` | rainbow, red, green, blue, white, off |
| PC → Board | `C255,128,0` + newline | custom colour |
| PC → Board | one byte 1-30 | animation speed |

## License

GPL-3.0, see [LICENSE](LICENSE).
