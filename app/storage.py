# -*- coding: utf-8 -*-
from __future__ import annotations
"""
storage.py
──────────
Nustatymų ir profilių skaitymas/rašymas į JSON failus.
Failai saugomi %APPDATA%/StreamDeckController/ – veikia tiek .py tiek .exe režime.
Taip pat Windows registry pagalbinės funkcijos „paleisti su Windows" funkcijai.

Importuojama iš: app.py
"""

import json
import os
import sys
import winreg

# ── Duomenų aplankas ──────────────────────────────────────────────────────
# %APPDATA%\StreamDeckController\ – visada pastovus, neišnyksta po perkrovimo,
# veikia ir kai programa paleista kaip .exe (PyInstaller _MEIPASS problemą apeina)
_APP_NAME  = "StreamDeckController"
_APPDATA   = os.environ.get("APPDATA", os.path.expanduser("~"))
DATA_DIR   = os.path.join(_APPDATA, _APP_NAME)

# Sukuriame aplanką jei jo nėra
os.makedirs(DATA_DIR, exist_ok=True)

PROFILES_FILE = os.path.join(DATA_DIR, "profiles.json")
SETTINGS_FILE = os.path.join(DATA_DIR, "settings.json")

# ── Registry konstantos ───────────────────────────────────────────────────
_STARTUP_KEY  = r"Software\Microsoft\Windows\CurrentVersion\Run"
_STARTUP_NAME = "StreamDeckController"


# ── Nustatymai ────────────────────────────────────────────────────────────

def load_settings() -> dict:
    """Grąžina nustatymų žodyną iš settings.json. Jei failas neegzistuoja – grąžina numatytuosius."""
    try:
        with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"language": "EN", "last_profile": ""}


def save_settings(data: dict) -> None:
    """Išsaugo nustatymų žodyną į settings.json."""
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    except Exception:
        pass


# ── Profiliai ─────────────────────────────────────────────────────────────

def load_profiles() -> dict:
    """Grąžina visų profilių žodyną iš profiles.json."""
    try:
        with open(PROFILES_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_profiles(data: dict) -> None:
    """Išsaugo profilių žodyną į profiles.json."""
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(PROFILES_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    except Exception:
        pass


def get_data_dir() -> str:
    """Grąžina duomenų aplanko kelią (naudinga UI rodymui)."""
    return DATA_DIR


# ── Windows startup registry ──────────────────────────────────────────────

def startup_is_enabled() -> bool:
    """Patikrina, ar programa įtraukta į Windows paleidimo sąrašą."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _STARTUP_KEY) as k:
            winreg.QueryValueEx(k, _STARTUP_NAME)
            return True
    except FileNotFoundError:
        return False
    except Exception:
        return False


def startup_set(enabled: bool) -> bool:
    """
    Prideda arba pašalina programą iš Windows paleidimo sąrašo.
    Grąžina True jei operacija pavyko.
    """
    try:
        if getattr(sys, "frozen", False):
            target = f'"{sys.executable}" --minimized'
        else:
            target = f'"{sys.executable}" "{os.path.abspath(sys.argv[0])}" --minimized'
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, _STARTUP_KEY, 0,
            winreg.KEY_SET_VALUE
        ) as k:
            if enabled:
                winreg.SetValueEx(k, _STARTUP_NAME, 0, winreg.REG_SZ, target)
            else:
                try:
                    winreg.DeleteValue(k, _STARTUP_NAME)
                except FileNotFoundError:
                    pass
        return True
    except Exception:
        return False