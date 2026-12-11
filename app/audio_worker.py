# -*- coding: utf-8 -*-
from __future__ import annotations
"""
audio_worker.py
───────────────
Fono thread'as garso valdymui per pycaw.
Master volume pataisytas – naudoja IMMDeviceEnumerator tiesiai (kaip mic).
"""

import logging
import threading
import time

import pythoncom
import comtypes.client
import screen_brightness_control as sbc

logger = logging.getLogger(__name__)

from comtypes import CLSCTX_ALL
from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume, IMMDeviceEnumerator

eRender  = 0  # garsiakalbiai / render
eCapture = 1  # mikrofonas / capture
eConsole = 0  # numatytasis

_ENUMERATOR_CLSID = "{BCDE0395-E52F-467C-8E3D-C4579291692E}"


def _get_endpoint_volume(data_flow: int) -> IAudioEndpointVolume:
    """
    Universali pagalbinė funkcija – grąžina IAudioEndpointVolume
    numatytajam render (0) arba capture (1) įrenginiui.
    Naudojama tiek master volume tiek mic volume.
    """
    obj        = comtypes.client.CreateObject(
        _ENUMERATOR_CLSID,
        interface=comtypes.IUnknown,
        clsctx=CLSCTX_ALL,
    )
    enumerator = obj.QueryInterface(IMMDeviceEnumerator)
    device     = enumerator.GetDefaultAudioEndpoint(data_flow, eConsole)
    endpoint   = device.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
    return endpoint.QueryInterface(IAudioEndpointVolume)


class _BrightnessWorker(threading.Thread):
    """
    Ekrano ryškumo keitimas (DDC/CI per I2C į išorinį monitorių) trunka
    ~100-150ms ir gali užstrigti dar ilgiau, tad jis vykdomas SAVO thread'e –
    kitaip lėtas monitorius stabdytų ir garsumo keitimą. Naudojamas tik
    naujausias pageidaujamas ryškumas; kad nebūtų "pamesta" galutinė
    knobo padėtis, po ribojimo pauzės pritaikoma būtent ji.
    """

    _MIN_INTERVAL = 0.3
    _FAIL_BACKOFF = 5.0

    def __init__(self) -> None:
        super().__init__(daemon=True)
        self._lock = threading.Lock()
        self._event = threading.Event()
        self._pending: float | None = None
        self._fail_until = 0.0
        self._last_pct: int | None = None
        self._last_apply = 0.0
        self.running = True

    def request(self, vol: float) -> None:
        with self._lock:
            self._pending = vol
        if not self.is_alive() and self.running:
            try:
                self.start()
            except RuntimeError:
                pass  # jau paleistas
        self._event.set()

    def run(self) -> None:
        pythoncom.CoInitialize()
        try:
            while self.running:
                self._event.wait()
                self._event.clear()
                while self.running:
                    wait = self._MIN_INTERVAL - (time.monotonic() - self._last_apply)
                    if wait > 0:
                        time.sleep(wait)
                    with self._lock:
                        vol, self._pending = self._pending, None
                    if vol is None:
                        break
                    self._apply(vol)
        finally:
            pythoncom.CoUninitialize()

    def _apply(self, vol: float) -> None:
        now = time.monotonic()
        if now < self._fail_until:
            return
        pct = round(max(0.0, min(1.0, vol)) * 100)
        if pct == self._last_pct:
            return
        try:
            sbc.set_brightness(pct)
            self._last_pct = pct
            self._last_apply = time.monotonic()
        except Exception:
            self._fail_until = now + self._FAIL_BACKOFF
            logger.warning(
                "Failed to set screen brightness (no controllable display?); "
                "will retry in %.0fs", self._FAIL_BACKOFF,
            )

    def stop(self) -> None:
        self.running = False
        self._event.set()


class AudioWorker(threading.Thread):
    """
    Daemon thread'as garso valdymui.
    request() metodas priima užduotis, run() jas vykdo fone.
    """

    # Kiek laiko galima pakartotinai naudoti tą patį COM endpoint/sesijų
    # sąrašą, prieš iš naujo juos gaunant. Master/mic endpoint COM objekto
    # kūrimas ir GetAllSessions() yra santykinai brangios operacijos – be
    # šio talpyklos kešavimo, greitai besikeičiantys (arba tiesiog
    # "drebantys") potenciometro skaitymai (~100/sek) šaukdavo šias
    # operacijas kiekvieną kartą iš naujo ir apkraudavo CPU.
    _CACHE_TTL = 1.5
    # Jei įrenginio/sesijų gavimas nepavyksta (pvz. sistemoje visai nėra
    # numatytojo mikrofono), nebandome iš naujo kiekvieną kartą – laukiame
    # šitiek prieš kitą bandymą, kad nesusidarytų karštas klaidos ciklas
    # (COM klaida + logavimas ~100x/sek).
    _FAIL_BACKOFF = 5.0

    def __init__(self) -> None:
        super().__init__(daemon=True)
        self._lock    = threading.Lock()
        self._pending: dict[int, tuple[str, float]] = {}
        self._event   = threading.Event()
        self.running  = True

        self._render_endpoint = None
        self._render_endpoint_time = 0.0
        self._render_fail_until = 0.0
        self._capture_endpoint = None
        self._capture_endpoint_time = 0.0
        self._capture_fail_until = 0.0
        self._sessions_cache: list = []
        self._sessions_cache_time = 0.0
        self._sessions_fail_until = 0.0
        self._brightness = _BrightnessWorker()

    def request(self, index: int, target: str, vol: float) -> None:
        """
        Įrašo garso užduotį į eilę (debounce – tik paskutinė pozicija vykdoma).
        index  – unikalus raktas (knob * 10 + target_index)
        target – "master" | "mic" | "process.exe"
        vol    – 0.0 – 1.0
        """
        if target == "brightness":
            self._brightness.request(vol)
            return
        with self._lock:
            self._pending[index] = (target, vol)
        self._event.set()

    def run(self) -> None:
        pythoncom.CoInitialize()
        try:
            while self.running:
                self._event.wait()
                self._event.clear()
                with self._lock:
                    tasks = dict(self._pending)
                    self._pending.clear()
                for target, vol in tasks.values():
                    self._apply(target, vol)
        finally:
            pythoncom.CoUninitialize()

    def _get_render_endpoint(self) -> IAudioEndpointVolume | None:
        now = time.monotonic()
        if now < self._render_fail_until:
            return None
        if self._render_endpoint is None or (now - self._render_endpoint_time) > self._CACHE_TTL:
            try:
                self._render_endpoint = _get_endpoint_volume(eRender)
                self._render_endpoint_time = now
            except Exception:
                self._render_endpoint = None
                self._render_fail_until = now + self._FAIL_BACKOFF
                logger.warning(
                    "No default playback audio device available; will retry in %.0fs",
                    self._FAIL_BACKOFF,
                )
                return None
        return self._render_endpoint

    def _get_capture_endpoint(self) -> IAudioEndpointVolume | None:
        now = time.monotonic()
        if now < self._capture_fail_until:
            return None
        if self._capture_endpoint is None or (now - self._capture_endpoint_time) > self._CACHE_TTL:
            try:
                self._capture_endpoint = _get_endpoint_volume(eCapture)
                self._capture_endpoint_time = now
            except Exception:
                self._capture_endpoint = None
                self._capture_fail_until = now + self._FAIL_BACKOFF
                logger.warning(
                    "No default microphone (capture) device available; will retry in %.0fs",
                    self._FAIL_BACKOFF,
                )
                return None
        return self._capture_endpoint

    def _get_sessions(self) -> list:
        now = time.monotonic()
        if now < self._sessions_fail_until:
            return self._sessions_cache
        if not self._sessions_cache or (now - self._sessions_cache_time) > self._CACHE_TTL:
            try:
                self._sessions_cache = list(AudioUtilities.GetAllSessions())
                self._sessions_cache_time = now
            except Exception:
                self._sessions_fail_until = now + self._FAIL_BACKOFF
                logger.warning(
                    "Failed to enumerate audio sessions; will retry in %.0fs",
                    self._FAIL_BACKOFF,
                )
        return self._sessions_cache

    def _apply(self, target: str, vol: float) -> None:
        vol = max(0.0, min(1.0, vol))
        try:
            if target == "master":
                # ── Master Volume (per IMMDeviceEnumerator render) ─
                volume = self._get_render_endpoint()
                if volume is not None:
                    volume.SetMasterVolumeLevelScalar(vol, None)

            elif target == "mic":
                # ── Mikrofonas (per IMMDeviceEnumerator capture) ───
                volume = self._get_capture_endpoint()
                if volume is not None:
                    volume.SetMasterVolumeLevelScalar(vol, None)

            else:
                # ── Konkreti programa pagal .exe pavadinimą ────────
                for session in self._get_sessions():
                    if session.Process:
                        if target.lower() in session.Process.name().lower():
                            session.SimpleAudioVolume.SetMasterVolume(vol, None)

        except Exception:
            # Netikėta klaida net su jau kešuotu endpoint/sesija (pvz.
            # įrenginys pašalintas per patį kvietimą) – išvalome talpyklą,
            # kad kitas bandymas gautų šviežią COM objektą, ir užloginame.
            self._render_endpoint = None
            self._capture_endpoint = None
            self._sessions_cache = []
            logger.exception("Audio apply failed for target=%r vol=%.3f", target, vol)

    def stop(self) -> None:
        self.running = False
        self._event.set()
        self._brightness.stop()