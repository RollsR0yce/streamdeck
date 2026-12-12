# -*- coding: utf-8 -*-
"""
main.py
───────
Paleidimo taškas. Paleisti: python main.py
"""

import logging
import os
import sys
from logging.handlers import RotatingFileHandler

from storage import DATA_DIR


def _setup_logging() -> None:
    """Klaidos nebeturi būti tyliai praryjamos – jos rašomos į
    %APPDATA%/StreamDeckController/app.log, kad būtų galima diagnozuoti
    problemas net kai programa paleista kaip .exe be konsolės."""
    log_path = os.path.join(DATA_DIR, "app.log")
    handler = RotatingFileHandler(
        log_path, maxBytes=1_000_000, backupCount=2, encoding="utf-8"
    )
    handler.setFormatter(logging.Formatter(
        "%(asctime)s %(levelname)s %(name)s: %(message)s"
    ))
    logging.getLogger().addHandler(handler)
    logging.getLogger().setLevel(logging.INFO)

    # screen_brightness_control bando aptikti nešiojamojo ekrano WMI
    # sąsają kiekvieną kartą – kompiuteriuose be integruoto ekrano tai
    # visada nepavyksta ir be šio nutildymo užterštų logą nekenksmingais
    # įspėjimais kiekvieną kartą, kai knobas keičia ryškumą.
    logging.getLogger("screen_brightness_control").setLevel(logging.ERROR)


_setup_logging()

import instance

# Antra kopija nieko neatidaro: parodo jau veikiančią ir baigia darbą.
# Paleidžiant su Windows (--minimized) langas rodomas nebus.
if not instance.acquire(signal="--minimized" not in sys.argv):
    sys.exit(0)

from app import PultoApp, show_current

instance.listen(show_current)

if __name__ == "__main__":
    app = PultoApp()
    app.mainloop()
