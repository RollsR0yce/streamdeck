# -*- coding: utf-8 -*-
from __future__ import annotations
"""
instance.py
───────────
Leidžia veikti tik vienai programos kopijai. Antras paleidimas nieko naujo neatidaro:
jis tik pasako jau veikiančiai kopijai parodyti langą ir pats iškart baigia darbą.

Pagrindas – vardinis Windows įvykis (event): jį sukuria pirma kopija, o antra mato, kad jis jau yra.
"""

import ctypes
import logging
import threading
from ctypes import wintypes

logger = logging.getLogger(__name__)

kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
kernel32.CreateEventW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR]
kernel32.CreateEventW.restype = wintypes.HANDLE
kernel32.SetEvent.argtypes = [wintypes.HANDLE]
kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
kernel32.WaitForSingleObject.restype = wintypes.DWORD

EVENT_NAME = "Local\\StreamDeckController.ShowWindow"
ERROR_ALREADY_EXISTS = 183
INFINITE = 0xFFFFFFFF
WAIT_OBJECT_0 = 0

_event = None


def acquire(signal: bool = True) -> bool:
    """True – tai pirma kopija (tęsiame). False – jau veikia kita kopija, ji gavo signalą parodyti langą."""
    global _event
    _event = kernel32.CreateEventW(None, False, False, EVENT_NAME)
    if not _event:
        logger.warning("Single-instance event could not be created; allowing this instance to run")
        return True
    if ctypes.get_last_error() == ERROR_ALREADY_EXISTS:
        if signal:
            kernel32.SetEvent(_event)
        return False
    return True


def listen(callback) -> None:
    """Kai kita kopija paleidžiama iš naujo, iškviečia callback (kitoje gijoje)."""
    event = _event
    if not event:
        return

    def loop():
        while kernel32.WaitForSingleObject(event, INFINITE) == WAIT_OBJECT_0:
            try:
                callback()
            except Exception:
                logger.exception("Show-window callback failed")

    threading.Thread(target=loop, name="single-instance", daemon=True).start()
