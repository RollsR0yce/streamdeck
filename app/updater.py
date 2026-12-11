# -*- coding: utf-8 -*-
from __future__ import annotations
"""
updater.py - tikrina GitHub Releases, ar yra naujesnė versija.
Nieko neatsisiunčia ir nepaleidžia: tik praneša vartotojui ir pateikia
release puslapio nuorodą, kurią atidaro naršyklė.
"""

import json
import urllib.request
from typing import Callable, Optional, Tuple

from constants import APP_VERSION, GH_API


def _version_tuple(s: str) -> Tuple[int, ...]:
    try:
        return tuple(int(x) for x in s.split("."))
    except Exception:
        return (0,)


def _has_exe_asset(assets: list) -> bool:
    return any(a.get("name", "").endswith(".exe") for a in assets)


def fetch_latest_version() -> Tuple[Optional[str], Optional[str]]:
    """Grąžina (naujausia versija, release puslapio URL).
    URL yra None, jei release'e nėra .exe failo."""
    try:
        req = urllib.request.Request(
            GH_API,
            headers={
                "Accept": "application/vnd.github+json",
                "User-Agent": "StreamDeck-Updater",
            }
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode())
        latest = data.get("tag_name", "").lstrip("v")
        if not latest:
            return None, None
        release_url = data.get("html_url") if _has_exe_asset(data.get("assets", [])) else None
        return latest, release_url
    except Exception:
        return None, None


def check_update(on_update_found: Callable) -> None:
    latest, release_url = fetch_latest_version()
    if not latest or not release_url:
        return
    if _version_tuple(latest) <= _version_tuple(APP_VERSION):
        return
    on_update_found(latest, release_url)
