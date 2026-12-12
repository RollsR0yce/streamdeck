# -*- coding: utf-8 -*-
from __future__ import annotations
"""
tray.py
───────
Pranešimų srities (tray) ikona.

* Ikona sukuriama VIENĄ kartą programos paleidimo metu ir gyvuoja kol programa veikia.
* Jei Windows paleidimo metu užduočių juosta dar nepasiruošusi (arba Explorer persikrauna),
  ikona atstatoma pati: per "TaskbarCreated" žinutę ir periodiškai tikrinant.
* Kairys paspaudimas – parodo langą, dešinys – meniu (Open / Exit).
* stop() pašalina ikoną, kad neliktų "vaiduoklių".
"""

import ctypes
import logging
import os
import threading
from ctypes import wintypes

logger = logging.getLogger(__name__)

user32 = ctypes.WinDLL("user32", use_last_error=True)
shell32 = ctypes.WinDLL("shell32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)

WM_DESTROY = 0x0002
WM_CLOSE = 0x0010
WM_TIMER = 0x0113
WM_LBUTTONUP = 0x0202
WM_LBUTTONDBLCLK = 0x0203
WM_RBUTTONUP = 0x0205
WM_NULL = 0x0000
WM_TRAY = 0x8000 + 1

NIM_ADD, NIM_MODIFY, NIM_DELETE = 0, 1, 2
NIF_MESSAGE, NIF_ICON, NIF_TIP = 0x1, 0x2, 0x4

MF_STRING = 0x0
TPM_RETURNCMD, TPM_NONOTIFY, TPM_RIGHTBUTTON = 0x0100, 0x0080, 0x0002
IMAGE_ICON, LR_LOADFROMFILE = 1, 0x10
IDI_APPLICATION = 32512
SM_CXSMICON = 49

CLASS_NAME = "StreamDeckControllerTray"
TIMER_ID = 1
REPAIR_INTERVAL_MS = 10_000

CMD_OPEN, CMD_EXIT = 1, 2


class GUID(ctypes.Structure):
    _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD),
                ("Data3", wintypes.WORD), ("Data4", ctypes.c_ubyte * 8)]


class NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("hWnd", wintypes.HWND),
        ("uID", wintypes.UINT),
        ("uFlags", wintypes.UINT),
        ("uCallbackMessage", wintypes.UINT),
        ("hIcon", wintypes.HICON),
        ("szTip", wintypes.WCHAR * 128),
        ("dwState", wintypes.DWORD),
        ("dwStateMask", wintypes.DWORD),
        ("szInfo", wintypes.WCHAR * 256),
        ("uVersion", wintypes.UINT),
        ("szInfoTitle", wintypes.WCHAR * 64),
        ("dwInfoFlags", wintypes.DWORD),
        ("guidItem", GUID),
        ("hBalloonIcon", wintypes.HICON),
    ]


class WNDCLASSW(ctypes.Structure):
    _fields_ = [
        ("style", wintypes.UINT),
        ("lpfnWndProc", WNDPROC),
        ("cbClsExtra", ctypes.c_int),
        ("cbWndExtra", ctypes.c_int),
        ("hInstance", wintypes.HINSTANCE),
        ("hIcon", wintypes.HICON),
        ("hCursor", wintypes.HANDLE),
        ("hbrBackground", wintypes.HBRUSH),
        ("lpszMenuName", wintypes.LPCWSTR),
        ("lpszClassName", wintypes.LPCWSTR),
    ]


user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.DefWindowProcW.restype = LRESULT
user32.RegisterClassW.argtypes = [ctypes.POINTER(WNDCLASSW)]
user32.RegisterClassW.restype = wintypes.ATOM
user32.CreateWindowExW.argtypes = [
    wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
    ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
    wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID,
]
user32.CreateWindowExW.restype = wintypes.HWND
user32.DestroyWindow.argtypes = [wintypes.HWND]
user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
user32.GetMessageW.restype = ctypes.c_int
user32.TranslateMessage.argtypes = [ctypes.POINTER(wintypes.MSG)]
user32.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]
user32.PostQuitMessage.argtypes = [ctypes.c_int]
user32.SetTimer.argtypes = [wintypes.HWND, ctypes.c_size_t, wintypes.UINT, wintypes.LPVOID]
user32.KillTimer.argtypes = [wintypes.HWND, ctypes.c_size_t]
user32.LoadImageW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT,
                              ctypes.c_int, ctypes.c_int, wintypes.UINT]
user32.LoadImageW.restype = wintypes.HANDLE
user32.LoadIconW.argtypes = [wintypes.HINSTANCE, ctypes.c_void_p]
user32.LoadIconW.restype = wintypes.HICON
user32.GetSystemMetrics.argtypes = [ctypes.c_int]
user32.RegisterWindowMessageW.argtypes = [wintypes.LPCWSTR]
user32.RegisterWindowMessageW.restype = wintypes.UINT
user32.CreatePopupMenu.restype = wintypes.HMENU
user32.AppendMenuW.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_size_t, wintypes.LPCWSTR]
user32.SetMenuDefaultItem.argtypes = [wintypes.HMENU, wintypes.UINT, wintypes.UINT]
user32.TrackPopupMenu.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_int, ctypes.c_int,
                                  ctypes.c_int, wintypes.HWND, wintypes.LPVOID]
user32.TrackPopupMenu.restype = ctypes.c_int
user32.DestroyMenu.argtypes = [wintypes.HMENU]
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
shell32.Shell_NotifyIconW.argtypes = [wintypes.DWORD, ctypes.POINTER(NOTIFYICONDATAW)]
shell32.Shell_NotifyIconW.restype = wintypes.BOOL
kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
kernel32.GetModuleHandleW.restype = wintypes.HMODULE

# Visi tray langai naudoja VIENĄ modulio lygio callback'ą – jis niekada nesunaikinamas,
# todėl kalbos keitimas (kuris perkuria programą) negali jo "nuversti".
_owners: dict[int, "TrayIcon"] = {}
_class_lock = threading.Lock()
_class_registered = False


def _dispatch(hwnd, msg, wparam, lparam):
    tray = _owners.get(hwnd)
    if tray is not None:
        try:
            result = tray._handle(hwnd, msg, wparam, lparam)
            if result is not None:
                return result
        except Exception:
            logger.exception("Tray message handler failed")
    return user32.DefWindowProcW(hwnd, msg, wparam, lparam)


_wndproc = WNDPROC(_dispatch)


def _register_class(hinstance) -> None:
    global _class_registered
    with _class_lock:
        if _class_registered:
            return
        wc = WNDCLASSW()
        wc.lpfnWndProc = _wndproc
        wc.hInstance = hinstance
        wc.lpszClassName = CLASS_NAME
        if not user32.RegisterClassW(ctypes.byref(wc)):
            raise ctypes.WinError(ctypes.get_last_error())
        _class_registered = True


class TrayIcon:
    def __init__(self, tooltip, icon_path, open_label, exit_label, on_show, on_exit):
        self._tooltip = tooltip
        self._icon_path = icon_path
        self._open_label = open_label
        self._exit_label = exit_label
        self._on_show = on_show
        self._on_exit = on_exit
        self._hwnd = None
        self._nid = None
        self._taskbar_msg = 0
        self._ready = threading.Event()
        self._thread = threading.Thread(target=self._run, name="tray", daemon=True)

    def start(self, wait: float = 3.0) -> None:
        self._thread.start()
        self._ready.wait(wait)

    def stop(self) -> None:
        hwnd, nid = self._hwnd, self._nid
        if not hwnd:
            return
        self._hwnd = None
        try:
            shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(nid))
        except Exception:
            logger.exception("Removing tray icon failed")
        user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)

    def _load_icon(self):
        if self._icon_path and os.path.exists(self._icon_path):
            size = user32.GetSystemMetrics(SM_CXSMICON) or 16
            icon = user32.LoadImageW(None, self._icon_path, IMAGE_ICON, size, size, LR_LOADFROMFILE)
            if icon:
                return icon
        return user32.LoadIconW(None, IDI_APPLICATION)

    def _run(self):
        try:
            hinstance = kernel32.GetModuleHandleW(None)
            _register_class(hinstance)
            self._taskbar_msg = user32.RegisterWindowMessageW("TaskbarCreated")
            # Paprastas (paslėptas) aukščiausio lygio langas, ne message-only: tik toks gauna
            # "TaskbarCreated" transliaciją.
            hwnd = user32.CreateWindowExW(0, CLASS_NAME, "Stream Deck Controller tray",
                                          0, 0, 0, 0, 0, None, None, hinstance, None)
            if not hwnd:
                raise ctypes.WinError(ctypes.get_last_error())
            _owners[hwnd] = self

            nid = NOTIFYICONDATAW()
            nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
            nid.hWnd = hwnd
            nid.uID = 1
            nid.uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP
            nid.uCallbackMessage = WM_TRAY
            nid.hIcon = self._load_icon()
            nid.szTip = self._tooltip[:127]
            self._nid = nid
            self._hwnd = hwnd

            self._add_icon()
            user32.SetTimer(hwnd, TIMER_ID, REPAIR_INTERVAL_MS, None)
        except Exception:
            logger.exception("Tray icon could not be created")
            self._ready.set()
            return
        self._ready.set()

        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))
        _owners.pop(hwnd, None)

    def _add_icon(self) -> bool:
        return bool(shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(self._nid)))

    def _ensure_icon(self) -> None:
        if self._nid is None:
            return
        if not shell32.Shell_NotifyIconW(NIM_MODIFY, ctypes.byref(self._nid)):
            self._add_icon()

    def _handle(self, hwnd, msg, wparam, lparam):
        if msg == WM_TRAY:
            event = lparam & 0xFFFF
            if event in (WM_LBUTTONUP, WM_LBUTTONDBLCLK):
                self._on_show()
            elif event == WM_RBUTTONUP:
                self._show_menu(hwnd)
            return 0
        if msg == self._taskbar_msg and self._taskbar_msg:
            self._add_icon()
            return 0
        if msg == WM_TIMER and self._hwnd:
            self._ensure_icon()
            return 0
        if msg == WM_CLOSE:
            user32.KillTimer(hwnd, TIMER_ID)
            user32.DestroyWindow(hwnd)
            return 0
        if msg == WM_DESTROY:
            user32.PostQuitMessage(0)
            return 0
        return None

    def _show_menu(self, hwnd) -> None:
        point = wintypes.POINT()
        user32.GetCursorPos(ctypes.byref(point))
        menu = user32.CreatePopupMenu()
        user32.AppendMenuW(menu, MF_STRING, CMD_OPEN, self._open_label)
        user32.AppendMenuW(menu, MF_STRING, CMD_EXIT, self._exit_label)
        user32.SetMenuDefaultItem(menu, CMD_OPEN, 0)
        user32.SetForegroundWindow(hwnd)
        cmd = user32.TrackPopupMenu(menu, TPM_RETURNCMD | TPM_NONOTIFY | TPM_RIGHTBUTTON,
                                    point.x, point.y, 0, hwnd, None)
        user32.PostMessageW(hwnd, WM_NULL, 0, 0)
        user32.DestroyMenu(menu)
        if cmd == CMD_OPEN:
            self._on_show()
        elif cmd == CMD_EXIT:
            self._on_exit()
