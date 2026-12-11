# -*- coding: utf-8 -*-
from __future__ import annotations
"""
keysend.py
──────────
Klavišų kombinacijų siuntimas per Win32 SendInput su virtualiais klavišų
kodais (VK), o ne per `keyboard` biblioteką.

Kodėl: `keyboard` biblioteka klavišų pavadinimus (pvz. "shift", "windows")
susieja su kodais priklausomai nuo aptikto klaviatūros išdėstymo, ir kai
kuriuose išdėstymuose (pvz. ispaniškame) tam tikri pavadinimai nerandami –
metama išimtis, kuri anksčiau buvo tyliai praryjama, todėl makrai
tiesiog "nieko nedarydavo" tokiems vartotojams.

Šis modulis vietoj to naudoja fiksuotus VK kodus daugumai specialiųjų
klavišų (nepriklauso nuo išdėstymo), o pavieniams simboliams (raidėms,
skaitmenims) naudoja `VkKeyScanW`, kuris teisingai atpažįsta simbolį
BET KOKIAME esamame Windows klaviatūros išdėstyme.
"""

import ctypes
import time

user32 = ctypes.windll.user32

INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_EXTENDEDKEY = 0x0001

PUL = ctypes.POINTER(ctypes.c_ulong)


class KeyBdInput(ctypes.Structure):
    _fields_ = [
        ("wVk", ctypes.c_ushort),
        ("wScan", ctypes.c_ushort),
        ("dwFlags", ctypes.c_ulong),
        ("time", ctypes.c_ulong),
        ("dwExtraInfo", PUL),
    ]


class HardwareInput(ctypes.Structure):
    _fields_ = [
        ("uMsg", ctypes.c_ulong),
        ("wParamL", ctypes.c_short),
        ("wParamH", ctypes.c_ushort),
    ]


class MouseInput(ctypes.Structure):
    _fields_ = [
        ("dx", ctypes.c_long),
        ("dy", ctypes.c_long),
        ("mouseData", ctypes.c_ulong),
        ("dwFlags", ctypes.c_ulong),
        ("time", ctypes.c_ulong),
        ("dwExtraInfo", PUL),
    ]


class _InputUnion(ctypes.Union):
    _fields_ = [("ki", KeyBdInput), ("mi", MouseInput), ("hi", HardwareInput)]


class Input(ctypes.Structure):
    _fields_ = [("type", ctypes.c_ulong), ("ii", _InputUnion)]


# Klavišai, kuriems Windows reikalauja KEYEVENTF_EXTENDEDKEY vėliavos.
_EXTENDED_VKS = {
    0x2D, 0x2E,               # Insert, Delete
    0x24, 0x23,               # Home, End
    0x21, 0x22,               # Page Up, Page Down
    0x26, 0x28, 0x25, 0x27,   # rodyklės
    0x5B, 0x5C, 0x5D,         # L/R Win, Menu (Apps)
    0x90,                     # Num Lock
    0x13,                     # Pause/Break
    0xAD, 0xAE, 0xAF,         # Volume mute/down/up
    0xB0, 0xB1, 0xB2, 0xB3,   # media next/prev/stop/play
    0xA6, 0xA7,               # browser back/forward
}

# Pavadinimai nepriklauso nuo klaviatūros išdėstymo – tai fiziniai/funkciniai
# klavišai, ne simboliai.
VK_MAP: dict[str, int] = {
    "ctrl": 0x11, "control": 0x11, "lctrl": 0xA2, "rctrl": 0xA3,
    "shift": 0x10, "lshift": 0xA0, "rshift": 0xA1,
    "alt": 0x12, "lalt": 0xA4, "ralt": 0xA5,
    "win": 0x5B, "windows": 0x5B, "cmd": 0x5B, "super": 0x5B,
    "enter": 0x0D, "return": 0x0D,
    "esc": 0x1B, "escape": 0x1B,
    "tab": 0x09,
    "space": 0x20, "spacebar": 0x20,
    "backspace": 0x08,
    "delete": 0x2E, "del": 0x2E,
    "insert": 0x2D, "ins": 0x2D,
    "home": 0x24,
    "end": 0x23,
    "pageup": 0x21, "page up": 0x21, "pgup": 0x21,
    "pagedown": 0x22, "page down": 0x22, "pgdn": 0x22,
    "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27,
    "printscreen": 0x2C, "print screen": 0x2C, "prtsc": 0x2C, "prtscn": 0x2C,
    "capslock": 0x14, "caps lock": 0x14,
    "numlock": 0x90,
    "scrolllock": 0x91, "scroll lock": 0x91,
    "pause": 0x13,
    "menu": 0x5D, "apps": 0x5D,
    # F1-F24
    **{f"f{i}": 0x70 + (i - 1) for i in range(1, 25)},
    # skaitmeninė klaviatūra
    **{f"num{i}": 0x60 + i for i in range(10)},
    "numpad add": 0x6B, "numpad+": 0x6B,
    "numpad subtract": 0x6D, "numpad-": 0x6D,
    "numpad multiply": 0x6A, "numpad*": 0x6A,
    "numpad divide": 0x6F, "numpad/": 0x6F,
    "numpad decimal": 0x6E,
    "numpad enter": 0x0D,
    # medija / garsas – naudojami _run_sys žemėlapyje
    "volume mute": 0xAD, "volume_mute": 0xAD, "mute": 0xAD,
    "volume up": 0xAF, "volume_up": 0xAF, "volumeup": 0xAF,
    "volume down": 0xAE, "volume_down": 0xAE, "volumedown": 0xAE,
    "play/pause": 0xB3, "media play pause": 0xB3, "play_pause": 0xB3, "playpause": 0xB3,
    "next track": 0xB0, "media next": 0xB0, "next": 0xB0,
    "previous track": 0xB1, "media prev": 0xB1, "prev": 0xB1, "previous": 0xB1,
    "media stop": 0xB2,
    "browser back": 0xA6,
    "browser forward": 0xA7,
}


def _resolve_vk(token: str) -> int | None:
    key = token.strip().lower()
    if not key:
        return None
    if key in VK_MAP:
        return VK_MAP[key]
    if len(key) == 1:
        # VkKeyScanW yra layout-aware – ras teisingą VK kodą bet kokiam
        # esamam Windows klaviatūros išdėstymui (LT, ES, DE ir t.t.)
        res = user32.VkKeyScanW(ord(key))
        if res != -1 and (res & 0xFF) != 0xFF:
            return res & 0xFF
    return None


def _send_vk(vk: int, key_up: bool) -> None:
    flags = KEYEVENTF_KEYUP if key_up else 0
    if vk in _EXTENDED_VKS:
        flags |= KEYEVENTF_EXTENDEDKEY
    extra = ctypes.pointer(ctypes.c_ulong(0))
    ii_ = _InputUnion()
    ii_.ki = KeyBdInput(vk, 0, flags, 0, extra)
    inp = Input(INPUT_KEYBOARD, ii_)
    user32.SendInput(1, ctypes.pointer(inp), ctypes.sizeof(inp))


def send_combo(combo: str) -> None:
    """
    Siunčia klavišų kombinaciją, pvz. "ctrl+shift+m", "win+d", "f5",
    "play/pause". Meta ValueError, jei kurio nors klavišo nepavyko
    atpažinti (neprarijama tyliai – kviečiantysis kodas turi tai
    užloginti).
    """
    tokens = [t for t in combo.split("+") if t.strip()]
    if not tokens:
        return

    vks = []
    for t in tokens:
        vk = _resolve_vk(t)
        if vk is None:
            raise ValueError(f"Nežinomas klavišas kombinacijoje {combo!r}: {t!r}")
        vks.append(vk)

    pressed = []
    try:
        for vk in vks:
            _send_vk(vk, key_up=False)
            pressed.append(vk)
            time.sleep(0.01)
    finally:
        for vk in reversed(pressed):
            _send_vk(vk, key_up=True)
            time.sleep(0.01)
