# -*- coding: utf-8 -*-
from __future__ import annotations
"""
app.py
──────
Pagrindinis programos klasė PultoApp.
Valdo: šoninę juostą, tab'us, serial ryšį, tray ikoną, atnaujinimus.

Importuoja iš:
  constants.py   → spalvos, kalbos, DEFAULT_APPS, AUDIO_PRESETS_MAP
  storage.py     → load/save settings & profiles, startup registry
  audio_worker.py→ AudioWorker
  updater.py     → check_update, fetch_latest_version (tik patikra, be atsisiuntimo)
  widgets.py     → SectionLabel, StyledButton, StyledCombo ir kt.
  ui_tabs.py     → build_*_tab funkcijos, open_color_picker
"""

import ctypes
import ctypes.wintypes
import logging
import os
import sys
import threading
import time

import customtkinter as ctk
import serial
import serial.tools.list_ports

import keysend

logger = logging.getLogger(__name__)

from constants import (
    APP_VERSION,
    AUDIO_PRESETS_MAP,
    DEFAULT_APPS,
    LANG,
    # spalvos
    ACCENT, ACCENT_DARK, BG_CARD, BG_DARK, BG_PANEL, BG_ROW,
    BORDER, BORDER_LIT, DANGER, SUCCESS, TEXT_DIM, TEXT_PRI, TEXT_SEC, WARNING,
    # tray
    IDI_APPLICATION, MF_STRING, NIF_ICON, NIF_MESSAGE, NIF_TIP,
    NIM_ADD, NIM_DELETE, TPM_NONOTIFY, TPM_RETURNCMD,
    WM_APP, WM_LBUTTONDBLCLK, WM_RBUTTONUP,
)
from storage import (
    load_settings, save_settings,
    load_profiles, save_profiles,
    startup_is_enabled, startup_set,
)
from audio_worker import AudioWorker
from updater import check_update, fetch_latest_version
from widgets import SectionLabel, StyledButton, DangerButton, LanguageSelector
from ui_tabs import (
    build_buttons_tab, build_audio_tab, build_shortcuts_tab,
    build_profiles_tab, build_settings_tab, open_color_picker,
)


# ── Win32 tray struktūra ──────────────────────────────────────────────────
class NOTIFYICONDATA(ctypes.Structure):
    _fields_ = [
        ("cbSize",           ctypes.c_ulong),
        ("hWnd",             ctypes.c_void_p),
        ("uID",              ctypes.c_uint),
        ("uFlags",           ctypes.c_uint),
        ("uCallbackMessage", ctypes.c_uint),
        ("hIcon",            ctypes.c_void_p),
        ("szTip",            ctypes.c_wchar * 128),
    ]


def shell_open(path: str) -> None:
    """Atidaro failą / URI per Windows ShellExecute."""
    ctypes.windll.shell32.ShellExecuteW(None, "open", path, None, None, 1)


# ══════════════════════════════════════════════════════════════════════════
class PultoApp(ctk.CTk):
    """
    Pagrindinis programos langas.
    Visi kiti moduliai yra pagalbiniai – šis failas juos surenka į vieną.
    """

    def __init__(self) -> None:
        super().__init__()

        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        # ── Duomenys ──────────────────────────────────────────────
        self.settings  = load_settings()
        self.lang_code = self.settings.get("language", "EN")
        self.T         = LANG[self.lang_code]
        self.profiles  = load_profiles()
        self.ser       = None
        self.running   = False
        # Per-target (index, sub-index) -> (last_vol, last_sent_monotonic)
        # naudojama listen()'e, kad nesiųstume audio_worker užduočių dėl
        # kiekvieno smulkaus potenciometro drebėjimo.
        self._last_vol_sent: dict[tuple[int, int], tuple[float, float]] = {}
        # Potenciometro "drebėjimo" (ADC triukšmo) išlyginimas – be šito
        # net ir su dažnio ribojimu reikšmė nuolat šiek tiek "kilnojasi",
        # o tai su ryškumo valdymu atrodo kaip mirgėjimas.
        self._slider_ema: dict[int, float] = {}
        # Šuolių (spike) atmetimas: kandidatai, kurie smarkiai skiriasi nuo
        # nusistovėjusios reikšmės, priimami tik kai pasikartoja kelis kartus.
        self._slider_pending: dict[int, list[int]] = {}

        self.custom_apps = dict(DEFAULT_APPS)

        # ── Audio worker ──────────────────────────────────────────
        self.audio_worker = AudioWorker()
        self.audio_worker.start()

        # ── Lango nustatymai ──────────────────────────────────────
        self.title(self.T["title"])
        self.geometry("1180x740")
        self.minsize(900, 600)
        self.configure(fg_color=BG_DARK)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # ── Ikona ─────────────────────────────────────────────────
        base = os.path.dirname(os.path.abspath(__file__))
        ico_path = os.path.join(base, "icon.ico")
        png_path = os.path.join(base, "icon.png")
        if os.path.exists(ico_path):
            try:
                self.iconbitmap(ico_path)
            except Exception:
                pass
        elif os.path.exists(png_path):
            try:
                import PIL.Image
                import PIL.ImageTk
                img = PIL.Image.open(png_path).resize((32, 32))
                self._icon_img = PIL.ImageTk.PhotoImage(img)
                self.iconphoto(True, self._icon_img)
            except Exception:
                pass

        # ── Settings BooleanVar'ai (naudojami ui_tabs.py) ─────────
        self.bg_var      = ctk.BooleanVar(value=self.settings.get("run_in_background", True))
        self.autocon_var = ctk.BooleanVar(value=self.settings.get("auto_connect", True))
        self.startup_var = ctk.BooleanVar(value=startup_is_enabled())
        self.invert_var  = ctk.BooleanVar(value=self.settings.get("knob_invert", False))

        # ── UI statymas ───────────────────────────────────────────
        self._build_sidebar()
        self._build_main()

        # Minimized paleidimas (--minimized iš registry)
        if "--minimized" in sys.argv:
            self.after(100, self._minimize_to_tray)

        self.protocol("WM_DELETE_WINDOW", self.on_close)

        # Paskutinis profilis
        last = self.settings.get("last_profile", "")
        if last and last in self.profiles:
            self._apply_profile(self.profiles[last])

        # Fono atnaujinimo tikrinimas
        threading.Thread(
            target=check_update,
            args=(self._on_update_found,),
            daemon=True,
        ).start()

        # Auto-connect
        if self.settings.get("auto_connect", True):
            self.after(300, self._try_auto_connect)

    # ══════════════════════════════════════════════════════════════
    # ŠONINĖ JUOSTA
    # ══════════════════════════════════════════════════════════════
    def _build_sidebar(self) -> None:
        sb = ctk.CTkFrame(self, width=260, corner_radius=0,
                          fg_color=BG_PANEL, border_width=0)
        sb.grid(row=0, column=0, sticky="nsew")
        sb.grid_propagate(False)

        # ── Logo ──────────────────────────────────────────────────
        logo_f = ctk.CTkFrame(sb, fg_color=BG_CARD, corner_radius=0)
        logo_f.pack(fill="x")
        logo_inner = ctk.CTkFrame(logo_f, fg_color="transparent")
        logo_inner.pack(fill="x", padx=20, pady=18)

        badge = ctk.CTkFrame(logo_inner, fg_color=ACCENT,
                             corner_radius=10, width=36, height=36)
        badge.pack(side="left", padx=(0, 12))
        badge.pack_propagate(False)
        ctk.CTkLabel(badge, text="SD", font=("Segoe UI", 13, "bold"),
                     text_color="#fff").place(relx=.5, rely=.5, anchor="center")

        txt_f = ctk.CTkFrame(logo_inner, fg_color="transparent")
        txt_f.pack(side="left")
        ctk.CTkLabel(txt_f, text="Stream Deck",
                     font=("Segoe UI", 14, "bold"),
                     text_color=TEXT_PRI).pack(anchor="w")
        ctk.CTkLabel(txt_f, text=f"v{APP_VERSION}",
                     font=("Segoe UI", 10),
                     text_color=TEXT_SEC).pack(anchor="w")

        # ── Kalba ─────────────────────────────────────────────────
        lang_f = ctk.CTkFrame(sb, fg_color="transparent")
        lang_f.pack(fill="x", padx=16, pady=(16, 0))
        ctk.CTkLabel(lang_f, text=self.T["language"],
                     font=("Segoe UI", 9, "bold"),
                     text_color=TEXT_DIM).pack(anchor="w", pady=(0, 4))
        self.lang_menu = LanguageSelector(
            lang_f, current=self.lang_code,
            on_select=self._change_language,
        )
        self.lang_menu.pack(fill="x")

        # ── Jungtis ───────────────────────────────────────────────
        conn_f = ctk.CTkFrame(sb, fg_color=BG_CARD,
                              corner_radius=12, border_color=BORDER, border_width=1)
        conn_f.pack(fill="x", padx=16, pady=(14, 0))
        conn_inner = ctk.CTkFrame(conn_f, fg_color="transparent")
        conn_inner.pack(fill="x", padx=14, pady=14)

        ctk.CTkLabel(conn_inner, text=self.T["connection"],
                     font=("Segoe UI", 9, "bold"),
                     text_color=TEXT_DIM).pack(anchor="w", pady=(0, 6))

        self.port_menu = ctk.CTkOptionMenu(
            conn_inner, values=self.get_ports(),
            fg_color=BG_ROW, button_color=BORDER_LIT,
            button_hover_color=ACCENT,
            dropdown_fg_color=BG_CARD,
            dropdown_hover_color=BG_ROW,
            text_color=TEXT_PRI,
            font=("Segoe UI", 11),
            dynamic_resizing=False,
            height=32,
        )
        self.port_menu.pack(fill="x", pady=(0, 8))

        self.conn_btn = ctk.CTkButton(
            conn_inner, text=f"⬡  {self.T['connect']}",
            fg_color=ACCENT, hover_color=ACCENT_DARK,
            text_color="#fff",
            font=("Segoe UI", 12, "bold"),
            height=36, corner_radius=8,
            command=self.toggle_connection,
        )
        self.conn_btn.pack(fill="x", pady=(0, 10))

        # Status eilutė
        self.status_f = ctk.CTkFrame(conn_inner, fg_color=BG_ROW,
                                      corner_radius=6)
        self.status_f.pack(fill="x")
        status_inner = ctk.CTkFrame(self.status_f, fg_color="transparent")
        status_inner.pack(fill="x", padx=10, pady=6)
        self.status_dot = ctk.CTkLabel(status_inner, text="●",
                                        font=("Segoe UI", 9),
                                        text_color=TEXT_DIM)
        self.status_dot.pack(side="left")
        self.status_lbl = ctk.CTkLabel(status_inner,
                                        text=self.T["status_dis"],
                                        font=("Segoe UI", 11),
                                        text_color=TEXT_SEC)
        self.status_lbl.pack(side="left", padx=(6, 0))

        # ── RGB + greitis ─────────────────────────────────────────
        rgb_f = ctk.CTkFrame(sb, fg_color=BG_CARD,
                             corner_radius=12, border_color=BORDER, border_width=1)
        rgb_f.pack(fill="x", padx=16, pady=(12, 0))
        rgb_inner = ctk.CTkFrame(rgb_f, fg_color="transparent")
        rgb_inner.pack(fill="x", padx=14, pady=14)

        ctk.CTkLabel(rgb_inner, text=self.T["rgb_mode"],
                     font=("Segoe UI", 9, "bold"),
                     text_color=TEXT_DIM).pack(anchor="w", pady=(0, 6))

        self.rgb_menu = ctk.CTkOptionMenu(
            rgb_inner,
            values=["Rainbow", "Solid Red", "Solid Green",
                    "Solid Blue", "White", "Custom Color", "Off"],
            fg_color=BG_ROW, button_color=BORDER_LIT,
            button_hover_color=ACCENT,
            dropdown_fg_color=BG_CARD,
            dropdown_hover_color=BG_ROW,
            text_color=TEXT_PRI,
            font=("Segoe UI", 11),
            height=32,
            command=self.change_rgb,
        )
        self.rgb_menu.pack(fill="x", pady=(0, 12))

        ctk.CTkLabel(rgb_inner, text=self.T["led_speed"],
                     font=("Segoe UI", 9, "bold"),
                     text_color=TEXT_DIM).pack(anchor="w", pady=(0, 4))

        self.speed_slider = ctk.CTkSlider(
            rgb_inner, from_=1, to=30,
            button_color=ACCENT, button_hover_color=ACCENT_DARK,
            progress_color=ACCENT, fg_color=BG_ROW,
            height=16,
            command=self.change_speed,
        )
        self.speed_slider.set(10)
        self.speed_slider.pack(fill="x")

        spd_f = ctk.CTkFrame(rgb_inner, fg_color="transparent")
        spd_f.pack(fill="x", pady=(2, 0))
        ctk.CTkLabel(spd_f, text=self.T["slow"],
                     font=("Segoe UI", 9), text_color=TEXT_DIM).pack(side="left")
        ctk.CTkLabel(spd_f, text=self.T["fast"],
                     font=("Segoe UI", 9), text_color=TEXT_DIM).pack(side="right")

        # ── Device info kortelė ───────────────────────────────────
        self.info_card = ctk.CTkFrame(sb, fg_color=BG_ROW,
                                       corner_radius=12,
                                       border_color=BORDER, border_width=1)
        self.info_card.pack(fill="x", padx=16, pady=(12, 0))
        info_inner = ctk.CTkFrame(self.info_card, fg_color="transparent")
        info_inner.pack(fill="x", padx=14, pady=12)

        left_info = ctk.CTkFrame(info_inner, fg_color="transparent")
        left_info.pack(side="left", fill="x", expand=True)
        self.info_title = ctk.CTkLabel(left_info,
                                        text=self.T["waiting_title"],
                                        font=("Segoe UI", 11, "bold"),
                                        text_color=TEXT_PRI, anchor="w")
        self.info_title.pack(anchor="w")
        self.info_body = ctk.CTkLabel(left_info,
                                       text=self.T["waiting_body"],
                                       font=("Segoe UI", 10),
                                       text_color=TEXT_SEC, anchor="w",
                                       wraplength=160, justify="left")
        self.info_body.pack(anchor="w")

        self.info_dot = ctk.CTkLabel(info_inner, text="●",
                                      font=("Segoe UI", 14),
                                      text_color=TEXT_DIM)
        self.info_dot.pack(side="right")

    # ══════════════════════════════════════════════════════════════
    # PAGRINDINĖ SRITIS (tab'ai)
    # ══════════════════════════════════════════════════════════════
    def _build_main(self) -> None:
        main = ctk.CTkFrame(self, fg_color=BG_DARK, corner_radius=0)
        main.grid(row=0, column=1, sticky="nsew")
        main.grid_rowconfigure(0, weight=1)
        main.grid_columnconfigure(0, weight=1)

        tab_outer = ctk.CTkFrame(main, fg_color=BG_PANEL,
                                  corner_radius=14,
                                  border_color=BORDER, border_width=1)
        tab_outer.grid(row=0, column=0, sticky="nsew", padx=16, pady=16)
        tab_outer.grid_rowconfigure(0, weight=1)
        tab_outer.grid_columnconfigure(0, weight=1)

        self.tabs = ctk.CTkTabview(
            tab_outer,
            fg_color=BG_PANEL,
            segmented_button_fg_color=BG_CARD,
            segmented_button_selected_color=ACCENT,
            segmented_button_selected_hover_color=ACCENT_DARK,
            segmented_button_unselected_color=BG_CARD,
            segmented_button_unselected_hover_color=BG_ROW,
            text_color=TEXT_SEC,
            text_color_disabled=TEXT_DIM,
            border_width=0,
        )
        self.tabs.grid(row=0, column=0, sticky="nsew", padx=6, pady=6)

        for key in ["tab_buttons", "tab_audio", "tab_shortcuts",
                    "tab_profiles", "tab_settings"]:
            self.tabs.add(self.T[key])

        build_buttons_tab(self)
        build_audio_tab(self)
        build_shortcuts_tab(self)
        build_profiles_tab(self)
        build_settings_tab(self)

    # ══════════════════════════════════════════════════════════════
    # PAGALBINIAI METODAI
    # ══════════════════════════════════════════════════════════════
    def get_ports(self) -> list[str]:
        ports = [p.device for p in serial.tools.list_ports.comports()]
        return ports or [self.T["no_ports"]]

    def _flash_status(self, label, text: str, color=SUCCESS, delay: int = 2500) -> None:
        label.configure(text=text, text_color=color)
        self.after(delay, lambda: label.configure(text=""))

    def _change_language(self, lang: str) -> None:
        self.lang_code = lang
        self.settings["language"] = lang
        save_settings(self.settings)
        # Uždarome serial ryšį ir sustabdome audio worker'į prieš
        # perkraunant langą – kitaip COM portas lieka užrakintas ir
        # senas fono thread'as niekada nesustoja.
        self.running = False
        self.audio_worker.stop()
        if self.ser and self.ser.is_open:
            self.ser.close()
        self.destroy()
        PultoApp().mainloop()

    # ── Nuorodos ──────────────────────────────────────────────────
    def save_custom_app(self) -> None:
        name = self.new_app_name.get().strip()
        path = self.new_app_path.get().strip()
        if name and path:
            self.custom_apps[name] = path
            # Atnaujiname MultiKeyBind choices kiekviename mygtuke
            for action_widget, _ in self.btn_configs.values():
                if hasattr(action_widget, "_choices"):
                    action_widget._choices = list(self.custom_apps.keys())
            self.new_app_name.delete(0, "end")
            self.new_app_path.delete(0, "end")

    def _get_audio_targets(self, knob_index: int) -> list:
        """
        Grąžina target'ų sąrašą konkrečiam knob'ui.
        slider_selectors[i] yra MultiAudioSelector widget'as su .get_targets() metodu.
        """
        widget = self.slider_selectors.get(knob_index)
        if widget is None:
            return []
        if hasattr(widget, "get_targets"):
            return widget.get_targets()
        # Atsarginis: senas combo stilius
        display = widget.get()
        target  = AUDIO_PRESETS_MAP.get(display, display)
        return [target]

    # ── Profiliai ─────────────────────────────────────────────────
    def _collect_profile(self) -> dict:
        buttons = {}
        for key, (action_widget, custom_entry) in self.btn_configs.items():
            buttons[key] = {
                "actions":    action_widget.get(),       # "Discord, RGB On/Off"
                "custom_key": custom_entry.get().strip(), # "ctrl+c"
            }
        audio = {}
        for i, widget in self.slider_selectors.items():
            if hasattr(widget, "get_targets"):
                audio[str(i)] = widget.get_targets()
            else:
                audio[str(i)] = [widget.get()]
        return {"buttons": buttons, "audio": audio, "custom_apps": self.custom_apps}

    def _apply_profile(self, profile: dict) -> None:
        if "custom_apps" in profile:
            self.custom_apps = profile["custom_apps"]
        for key, cfg in profile.get("buttons", {}).items():
            if key in self.btn_configs:
                action_widget, custom_entry = self.btn_configs[key]
                # Suderinamas su senais profiliais (action/key) ir naujais (actions/custom_key)
                actions = cfg.get("actions", cfg.get("action", ""))
                custom  = cfg.get("custom_key", cfg.get("key", ""))
                action_widget.delete(0, "end")
                action_widget.insert(0, actions)
                custom_entry.delete(0, "end")
                custom_entry.insert(0, custom)
        for i_str, targets in profile.get("audio", {}).items():
            i = int(i_str)
            if i in self.slider_selectors:
                widget = self.slider_selectors[i]
                if hasattr(widget, "set_targets"):
                    if isinstance(targets, str):
                        targets = [targets]
                    widget.set_targets(targets)

    def _refresh_profile_list(self) -> None:
        names = list(self.profiles.keys()) or [self.T["no_profiles"]]
        self.load_profile_menu.configure(values=names)
        if self.profiles:
            self.load_profile_menu.set(list(self.profiles.keys())[0])

    def save_profile(self) -> None:
        name = self.save_name_entry.get().strip()
        if not name:
            self._flash_status(self.save_status, self.T["profile_name_warn"], WARNING)
            return
        self.profiles[name] = self._collect_profile()
        save_profiles(self.profiles)
        self.settings["last_profile"] = name
        save_settings(self.settings)
        self._refresh_profile_list()
        self.save_name_entry.delete(0, "end")
        self._flash_status(self.save_status, self.T["saved_ok"])

    def load_profile(self) -> None:
        name = self.load_profile_menu.get()
        if name in self.profiles:
            self._apply_profile(self.profiles[name])
            self.settings["last_profile"] = name
            save_settings(self.settings)
            self._flash_status(self.load_status, self.T["loaded_ok"])

    def delete_profile(self) -> None:
        name = self.load_profile_menu.get()
        if name in self.profiles:
            del self.profiles[name]
            save_profiles(self.profiles)
            self._refresh_profile_list()
            self._flash_status(self.load_status, self.T["deleted_ok"], DANGER)

    # ── Settings toggles ──────────────────────────────────────────
    def _toggle_startup(self) -> None:
        ok = startup_set(self.startup_var.get())
        if not ok:
            self.startup_var.set(not self.startup_var.get())

    def _toggle_autoconnect(self) -> None:
        self.settings["auto_connect"] = self.autocon_var.get()
        save_settings(self.settings)

    def _toggle_background(self) -> None:
        self.settings["run_in_background"] = self.bg_var.get()
        save_settings(self.settings)

    def _toggle_knob_invert(self) -> None:
        self.settings["knob_invert"] = self.invert_var.get()
        save_settings(self.settings)

    # ── Serial ryšys ─────────────────────────────────────────────
    def toggle_connection(self) -> None:
        if not self.running:
            try:
                self.ser     = serial.Serial(self.port_menu.get(), 115200, timeout=0.2)
                self.running = True
                self.conn_btn.configure(text=f"■  {self.T['stop']}",
                                        fg_color=DANGER, hover_color="#c0392b")
                self.status_dot.configure(text_color=SUCCESS)
                self.status_lbl.configure(text=self.T["status_con"], text_color=SUCCESS)
                self.info_dot.configure(text_color=SUCCESS)
                self.info_title.configure(text=self.T["device_connected"])
                self.info_body.configure(text=self.T["device_listening"])
                threading.Thread(target=self.listen, daemon=True).start()
                threading.Thread(target=self._restore_rgb, daemon=True).start()
            except Exception:
                logger.exception("Failed to open serial port %s", self.port_menu.get())
                self.status_dot.configure(text_color=DANGER)
                self.status_lbl.configure(text=self.T["status_err"], text_color=DANGER)
                self.info_dot.configure(text_color=DANGER)
        else:
            self.running = False
            if self.ser:
                self.ser.close()
            self.conn_btn.configure(text=f"⬡  {self.T['connect']}",
                                    fg_color=ACCENT, hover_color=ACCENT_DARK)
            self.status_dot.configure(text_color=TEXT_DIM)
            self.status_lbl.configure(text=self.T["status_dis"], text_color=TEXT_SEC)
            self.info_dot.configure(text_color=TEXT_DIM)
            self.info_title.configure(text=self.T["waiting_title"])
            self.info_body.configure(text=self.T["waiting_body"])
            self.after(1000, self._try_auto_connect)

    def _try_auto_connect(self) -> None:
        if self.running or not self.autocon_var.get():
            return
        threading.Thread(target=self._auto_connect_worker, daemon=True).start()

    def _auto_connect_worker(self) -> None:
        if self.running:
            return
        PRO_MICRO_VIDS = {0x1B4F, 0x2341, 0x1209, 0x2A03}
        found = None
        last  = self.settings.get("last_port", "")

        for p in serial.tools.list_ports.comports():
            if p.vid in PRO_MICRO_VIDS:
                found = p.device
                break

        if not found and last:
            if last in [p.device for p in serial.tools.list_ports.comports()]:
                found = last

        if not found:
            self.after(3000, self._try_auto_connect)
            return

        try:
            s = serial.Serial(found, 115200, timeout=1.0)
            time.sleep(1.5)
            s.reset_input_buffer()
            self.ser     = s
            self.running = True
            self.settings["last_port"] = found
            save_settings(self.settings)
            self.after(0, lambda p=found: self._set_connected_ui(p))
            threading.Thread(target=self.listen, daemon=True).start()
            threading.Thread(target=self._restore_rgb, daemon=True).start()
        except Exception:
            self.after(3000, self._try_auto_connect)

    def _set_connected_ui(self, port: str) -> None:
        self.port_menu.set(port)
        self.conn_btn.configure(text=f"■  {self.T['stop']}",
                                fg_color=DANGER, hover_color="#c0392b")
        self.status_dot.configure(text_color=SUCCESS)
        self.status_lbl.configure(text=self.T["status_con"], text_color=SUCCESS)
        self.info_dot.configure(text_color=SUCCESS)
        self.info_title.configure(text=self.T["device_connected"])
        self.info_body.configure(text=self.T["device_auto"].format(port=port))

    # ── RGB / greitis ─────────────────────────────────────────────
    def change_rgb(self, mode: str) -> None:
        """
        Pakeičia RGB režimą. Saugu kviesti iš bet kurio thread'o
        (pvz. iš listen() per mygtuko keybind) – UI atnaujinimas
        atliekamas per self.after, serial siuntimas yra thread-safe.
        """
        if mode == "Custom Color":
            # Color picker reikalauja main thread – jį atidarome per after
            self.after(0, lambda: open_color_picker(self))
            return

        # Išsaugome ankstesnę būseną toggle'ui
        current = self.settings.get("rgb_mode", "Rainbow")
        if mode == "Off" and current != "Off":
            self.settings["rgb_mode_before_off"] = current

        self.settings["rgb_mode"] = mode
        save_settings(self.settings)

        # Serial write – saugu iš bet kurio thread'o
        self._send_rgb(mode)

        # UI atnaujinimas – privalo būti main thread'e
        self.after(0, lambda m=mode: self.rgb_menu.set(m))

    def _send_rgb(self, mode: str) -> None:
        """Siunčia RGB komandą į Arduino jei prisijungta."""
        if not (self.ser and self.ser.is_open):
            return
        modes = {
            "Rainbow":     "R",
            "Solid Red":   "F",
            "Solid Green": "G",
            "Solid Blue":  "B",
            "White":       "W",
            "Off":         "O",
        }
        cmd = modes.get(mode)
        if cmd:
            try:
                self.ser.write(cmd.encode())
            except Exception:
                pass

    def _restore_rgb(self) -> None:
        """Atkuria išsaugotą RGB būseną po prisijungimo (daemon thread)."""
        import time as _time
        _time.sleep(1.5)  # Laukiame kol Arduino pilnai pasiruošia
        mode = self.settings.get("rgb_mode", "Rainbow")
        # UI atnaujinimas ir siuntimas turi būti main thread'e
        self.after(0, lambda m=mode: self._restore_rgb_ui(m))

    def _restore_rgb_ui(self, mode: str) -> None:
        """Vykdomas main thread'e – atnaujina UI ir siunčia komandą."""
        self.rgb_menu.set(mode)
        self._send_rgb(mode)

    def change_speed(self, val) -> None:
        if self.ser and self.ser.is_open:
            self.ser.write(bytes([int(val)]))

    # ── Veiksmų vykdymas ─────────────────────────────────────────
    def _do_action(self, choice: str, custom_key: str) -> None:
        """
        choice     – combo pasirinkimas (app pavadinimas iš DEFAULT_APPS)
        custom_key – MultiKeyBind.get() – gali būti app pavadinimai ir/arba klavišai
        """
        from constants import DEFAULT_APPS

        # Pirma vykdome combo pasirinkimą
        path = self.custom_apps.get(choice, "")
        if path.startswith("SYS:"):
            self._run_sys(path[4:], custom_key)
        elif path:
            shell_open(os.path.expandvars(path))
        elif custom_key:
            # custom_key gali būti keletas app/klavišų atskirtų kableliu
            self._run_multi(custom_key)

    def _run_sys(self, cmd: str, custom_key: str) -> None:
        sys_map = {
            "media_play_pause": lambda: keysend.send_combo("play/pause"),
            "media_next":       lambda: keysend.send_combo("next track"),
            "media_prev":       lambda: keysend.send_combo("previous track"),
            "media_mute":       lambda: keysend.send_combo("volume mute"),
            "shutdown":         lambda: os.system("shutdown /s /t 0"),
            "restart":          lambda: os.system("shutdown /r /t 0"),
            "sleep":            lambda: ctypes.windll.powrprof.SetSuspendState(0, 1, 0),
            "lock":             lambda: ctypes.windll.user32.LockWorkStation(),
            "screenshot":       lambda: keysend.send_combo("printscreen"),
            "snipping":         lambda: keysend.send_combo("win+shift+s"),
            "rgb_off":          lambda: self.change_rgb("Off"),
            "custom":           lambda: self._run_multi(custom_key),
        }
        action = sys_map.get(cmd)
        if action:
            try:
                action()
            except Exception:
                logger.exception("SYS action failed: %s", cmd)

    def _run_multi(self, keys_str: str) -> None:
        """
        Vykdo kelis veiksmus iš eilės – kiekvienas elementas gali būti:
          - app pavadinimas iš custom_apps  → atidaro programą
          - klavišų derinys                → siunčia klavišus per keysend
            (veikia nepriklausomai nuo klaviatūros išdėstymo)
        """
        if not keys_str:
            return
        items = [k.strip() for k in keys_str.split(",") if k.strip()]
        for item in items:
            path = self.custom_apps.get(item, "")
            if path.startswith("SYS:"):
                self._run_sys(path[4:], "")
            elif path:
                shell_open(os.path.expandvars(path))
            else:
                # Traktuojame kaip klavišų derinį
                try:
                    keysend.send_combo(item)
                    if len(items) > 1:
                        time.sleep(0.05)
                except Exception:
                    logger.exception("Macro key send failed for %r", item)

    # ── Serial klausymas ─────────────────────────────────────────
    # Minimalus reikšmės pokytis (dalimis nuo 0..1) ir minimalus laiko
    # tarpas tarp siuntimų vienam target'ui – apsaugo nuo potenciometro
    # "drebėjimo" triukšmo generuojant nuolatinį audio_worker srautą su
    # brangiu AudioUtilities.GetAllSessions() kvietimu kiekvienam pokyčiui.
    _VOL_CHANGE_THRESHOLD = 0.01
    _VOL_MIN_INTERVAL = 0.05
    # EMA (exponentinis judantis vidurkis) koeficientas potenciometro
    # skaitymams glodinti – mažesnė reikšmė = daugiau glodinimo.
    _SLIDER_EMA_ALPHA = 0.25
    # Kiek nuo pat krašto (dalimis nuo 0..1) "prisegti" prie tikro 0 / 1.0.
    # Potenciometrai retai fiziškai pasiekia tikrą 0 arba 1023 reikšmę
    # galiniuose padėtyse, tad be šito garsas/ryškumas niekada pilnai
    # neišsijungia/nepasiekia maksimumo, net pasukus iki pat galo.
    _SLIDER_END_SNAP = 0.03
    # Šuolių atmetimas: skirtumas (ADC vienetais 0..1023), nuo kurio
    # reikšmė laikoma įtartina; kiek eilučių iš eilės ji turi pasikartoti
    # (_SPIKE_CONFIRM) ir kokiu tikslumu (_SPIKE_AGREE), kad būtų priimta.
    _SPIKE_DELTA = 250
    _SPIKE_CONFIRM = 3
    _SPIKE_AGREE = 120

    def listen(self) -> None:
        # Blokuojantis skaitymas su timeout – kai duomenų nėra, thread'as
        # laukia OS lygyje (CPU ~0%), o ne suka ciklą tikrindamas in_waiting.
        try:
            self.ser.timeout = 0.2
        except Exception:
            pass

        # Skaitome DIDELIAIS gabalais, o ne po baitą. pyserial Windows'e
        # readline() daro kelis sistemos kvietimus KIEKVIENAM baitui, o
        # Arduino siunčia ~100 eilučių/sek – lėtesniame kompiuteryje
        # skaitymas nespėdavo, eilė kaupdavosi ir mygtuko paspaudimas
        # "pasiekdavo" programą su sekundžių vėlavimu.
        buf = b""
        while self.running:
            try:
                if not self.ser or not self.ser.is_open:
                    break

                first = self.ser.read(1)  # blokuoja iki 0.2s (timeout)
                if not first:
                    continue
                waiting = self.ser.in_waiting
                chunk = first + (self.ser.read(waiting) if waiting else b"")

                buf += chunk
                if len(buf) > 8192 and b"\n" not in buf:
                    buf = b""  # šiukšlės be eilutės pabaigos – nelaikome
                *lines, buf = buf.split(b"\n")

                latest_slider_line = None
                for raw_line in lines:
                    line = raw_line.decode("utf-8", errors="ignore").strip()
                    if not line:
                        continue
                    if line.startswith("B"):
                        # Mygtukai – įvykiai, apdorojami VISI ir iš eilės.
                        # Tkinter widget'ų skaitymas turi vykti main
                        # thread'e, o pats veiksmas – atskirame thread'e.
                        self.after(0, self._handle_button_press, line)
                    elif line.startswith("S"):
                        # Slankikliai – tai BŪSENA, ne įvykis: svarbi tik
                        # naujausia reikšmė, tarpinių galima nepaisyti.
                        latest_slider_line = line

                if latest_slider_line is not None:
                    self._process_slider_line(latest_slider_line)

            except Exception:
                logger.exception("Serial read error – treating device as disconnected")
                break

        # Jei čia atėjome bet vartotojas nesustabdė rankiniu būdu – reconnect
        if self.running:
            self.running = False
            if self.ser:
                try:
                    self.ser.close()
                except Exception:
                    pass
            self.after(0, self._on_device_disconnected)

    def _process_slider_line(self, line: str) -> None:
        now = time.monotonic()
        for i, v in enumerate(line[1:].split("|")):
            if i >= len(self.slider_selectors):
                break
            try:
                raw = int(v)
            except ValueError:
                continue

            raw = max(0, min(1023, raw))

            # Šuolių atmetimas: jei reikšmė staiga peršoko per didelį atstumą
            # (pvz. 600 -> 0 -> 600, būdinga blogam kontaktui / maitinimo
            # triukšmui), jos nepriimame iškart – tik kai _SPIKE_CONFIRM
            # eilučių iš eilės ji išlieka maždaug ta pati. Tikras greitas
            # pasukimas pasiekia naują reikšmę per ~30 ms, o pavienis šuolis
            # visiškai nepraeina.
            settled = self._slider_ema.get(i)
            if settled is not None and abs(raw - settled) > self._SPIKE_DELTA:
                pend = self._slider_pending.setdefault(i, [])
                if pend and abs(raw - pend[-1]) > self._SPIKE_AGREE:
                    pend.clear()
                pend.append(raw)
                if len(pend) < self._SPIKE_CONFIRM:
                    continue
                # patvirtinta – tai tikras judėjimas; perkeliame glodintuvą
                self._slider_ema[i] = float(raw)
            self._slider_pending.pop(i, None)

            # EMA glodinimas – nuramina potenciometro/ADC triukšmą.
            prev = self._slider_ema.get(i)
            smoothed = raw if prev is None else (
                self._SLIDER_EMA_ALPHA * raw
                + (1 - self._SLIDER_EMA_ALPHA) * prev
            )
            self._slider_ema[i] = smoothed

            vol = smoothed / 1023.0
            # "Prisegimas" prie galų – potenciometras retai fiziškai
            # pasiekia tikslų 0/1023 kraštuose.
            if vol <= self._SLIDER_END_SNAP:
                vol = 0.0
            elif vol >= 1.0 - self._SLIDER_END_SNAP:
                vol = 1.0

            if self.settings.get("knob_invert", False):
                vol = 1.0 - vol

            for idx, target in enumerate(self._get_audio_targets(i)):
                key = (i, idx)
                last = self._last_vol_sent.get(key)
                if last is not None:
                    last_vol, last_t = last
                    changed_enough = abs(vol - last_vol) >= self._VOL_CHANGE_THRESHOLD
                    waited_enough = (now - last_t) >= self._VOL_MIN_INTERVAL
                    # Abi sąlygos privalo tenkintis (AND), kitaip nuolatinis
                    # kitimas apeitų dažnio ribojimą.
                    if not (changed_enough and waited_enough):
                        continue
                self._last_vol_sent[key] = (vol, now)
                self.audio_worker.request(i * 10 + idx, target, vol)

    def _handle_button_press(self, line: str) -> None:
        """Vykdomas main thread'e (kviečiamas per self.after iš listen()).
        Saugiai perskaito Tkinter widget'ų būseną, o patį veiksmo vykdymą
        (kuris gali užtrukti – programos paleidimas, klavišų siuntimas)
        perduoda atskiram thread'ui, kad neužstrigtų UI."""
        action_widget, custom_entry = self.btn_configs.get(line, (None, None))
        if action_widget is None:
            return
        try:
            selected = action_widget.get()
            custom_key = custom_entry.get().strip()
        except Exception:
            logger.exception("Failed to read button config for %s", line)
            return
        threading.Thread(
            target=self._execute_button_action,
            args=(selected, custom_key),
            daemon=True,
        ).start()

    def _execute_button_action(self, selected: str, custom_key: str) -> None:
        try:
            if selected:
                self._run_multi(selected)
            if custom_key:
                self._run_multi(custom_key)
        except Exception:
            logger.exception(
                "Button action execution failed (selected=%r custom_key=%r)",
                selected, custom_key,
            )

    def _on_device_disconnected(self) -> None:
        """Iškviečiamas kai įrenginys netikėtai atjungiamas."""
        self.conn_btn.configure(text=f"⬡  {self.T['connect']}",
                                fg_color=ACCENT, hover_color=ACCENT_DARK)
        self.status_dot.configure(text_color=TEXT_DIM)
        self.status_lbl.configure(text=self.T["status_dis"], text_color=TEXT_SEC)
        self.info_dot.configure(text_color=TEXT_DIM)
        self.info_title.configure(text=self.T["waiting_title"])
        self.info_body.configure(text=self.T["waiting_body"])
        # Automatiškai bandyti prisijungti iš naujo
        if self.autocon_var.get():
            self.after(2000, self._try_auto_connect)

    # ── Atnaujinimai ─────────────────────────────────────────────
    def _on_update_found(self, version: str, release_url: str) -> None:
        self.after(0, lambda: self._show_update_dialog(version, release_url))

    def _manual_check_update(self) -> None:
        self.update_btn.configure(text=self.T["checking_updates"], state="disabled")

        def _run():
            latest, release_url = fetch_latest_version()

            def _ver(s):
                try:
                    return tuple(int(x) for x in s.split("."))
                except Exception:
                    return (0,)

            if not latest:
                self.after(0, lambda: self.update_btn.configure(
                    text=self.T["update_no_releases"], state="normal"))
                return

            if _ver(latest) <= _ver(APP_VERSION):
                self.after(0, lambda: self.update_btn.configure(
                    text=self.T["update_up_to_date"].format(v=APP_VERSION), state="normal"))
                self.after(3000, lambda: self.update_btn.configure(
                    text=self.T["check_updates"]))
                return

            self.after(0, lambda: self.update_btn.configure(
                text=self.T["check_updates"], state="normal"))
            if release_url:
                self.after(0, lambda: self._on_update_found(latest, release_url))
            else:
                self.after(0, lambda: self.update_btn.configure(
                    text=self.T["update_no_exe"].format(v=latest), state="normal"))

        threading.Thread(target=_run, daemon=True).start()

    def _show_update_dialog(self, version: str, release_url: str) -> None:
        """Praneša apie naują versiją. Nieko neatsisiunčia ir nepaleidžia –
        mygtukas tik atidaro release puslapį naršyklėje."""
        popup = ctk.CTkToplevel(self)
        popup.title("Update Available")
        popup.geometry("380x170")
        popup.configure(fg_color=BG_DARK)
        popup.grab_set()
        popup.resizable(False, False)

        card = ctk.CTkFrame(popup, fg_color=BG_PANEL,
                            corner_radius=12, border_color=BORDER, border_width=1)
        card.pack(fill="both", expand=True, padx=16, pady=16)

        ctk.CTkLabel(card, text=self.T["update_title"],
                     font=("Segoe UI", 16, "bold"), text_color=TEXT_PRI).pack(pady=(18, 4))
        ctk.CTkLabel(card,
                     text=self.T["update_body"].format(v=version),
                     font=("Segoe UI", 12), text_color=TEXT_SEC,
                     justify="center").pack(pady=(0, 12))

        btn_row = ctk.CTkFrame(card, fg_color="transparent")
        btn_row.pack(pady=(4, 0))

        def _open_page():
            if release_url.startswith("https://"):
                shell_open(release_url)
            popup.destroy()

        ctk.CTkButton(btn_row, text=self.T["update_now"], width=160, height=34,
                      fg_color=ACCENT, hover_color=ACCENT_DARK,
                      font=("Segoe UI", 12, "bold"),
                      command=_open_page).pack(side="left", padx=(0, 8))

        ctk.CTkButton(btn_row, text=self.T["update_skip"], width=80, height=34,
                      fg_color=BG_ROW, hover_color=BG_CARD,
                      text_color=TEXT_SEC, border_color=BORDER, border_width=1,
                      font=("Segoe UI", 12),
                      command=popup.destroy).pack(side="left")

    # ── Uždarymas / Tray ─────────────────────────────────────────
    def on_close(self) -> None:
        if self.bg_var.get():
            self._minimize_to_tray()
        else:
            self._full_exit()

    def _minimize_to_tray(self) -> None:
        self.withdraw()
        threading.Thread(target=self._tray_thread, daemon=True).start()

    def _full_exit(self) -> None:
        self.running = False
        self.audio_worker.stop()
        if self.ser and self.ser.is_open:
            self.ser.close()
        self.destroy()

    def _tray_thread(self) -> None:
        user32  = ctypes.windll.user32
        shell32 = ctypes.windll.shell32

        WNDPROC = ctypes.WINFUNCTYPE(
            ctypes.c_long, ctypes.c_void_p,
            ctypes.c_uint, ctypes.c_uint, ctypes.c_long
        )

        def wnd_proc(hwnd, msg, wparam, lparam):
            if msg == WM_APP + 1 and lparam in (WM_RBUTTONUP, WM_LBUTTONDBLCLK):
                self._tray_menu(hwnd)
            return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

        wnd_proc_cb = WNDPROC(wnd_proc)

        class WNDCLASS(ctypes.Structure):
            _fields_ = [
                ("style",         ctypes.c_uint),
                ("lpfnWndProc",   ctypes.c_void_p),
                ("cbClsExtra",    ctypes.c_int),
                ("cbWndExtra",    ctypes.c_int),
                ("hInstance",     ctypes.c_void_p),
                ("hIcon",         ctypes.c_void_p),
                ("hCursor",       ctypes.c_void_p),
                ("hbrBackground", ctypes.c_void_p),
                ("lpszMenuName",  ctypes.c_wchar_p),
                ("lpszClassName", ctypes.c_wchar_p),
            ]

        wc = WNDCLASS()
        wc.lpfnWndProc   = ctypes.cast(wnd_proc_cb, ctypes.c_void_p)
        wc.hInstance     = ctypes.windll.kernel32.GetModuleHandleW(None)
        wc.lpszClassName = "PRO_CTRL_TRAY"
        user32.RegisterClassW(ctypes.byref(wc))

        hwnd  = user32.CreateWindowExW(0, "PRO_CTRL_TRAY", "Stream Deck",
                                        0, 0, 0, 0, 0, None, None, wc.hInstance, None)
        hicon = user32.LoadIconW(None, ctypes.c_wchar_p(IDI_APPLICATION))

        nid = NOTIFYICONDATA()
        nid.cbSize           = ctypes.sizeof(NOTIFYICONDATA)
        nid.hWnd             = hwnd
        nid.uID              = 1
        nid.uFlags           = NIF_ICON | NIF_MESSAGE | NIF_TIP
        nid.uCallbackMessage = WM_APP + 1
        nid.hIcon            = hicon
        nid.szTip            = "Stream Deck"
        shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(nid))

        MSG = ctypes.wintypes.MSG
        msg = MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0):
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

        shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(nid))

    def _tray_menu(self, hwnd) -> None:
        user32 = ctypes.windll.user32
        pt     = ctypes.wintypes.POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        hmenu = user32.CreatePopupMenu()
        user32.AppendMenuW(hmenu, MF_STRING, 1, self.T["open"])
        user32.AppendMenuW(hmenu, MF_STRING, 2, self.T["exit"])
        user32.SetForegroundWindow(hwnd)
        cmd = user32.TrackPopupMenu(
            hmenu, TPM_RETURNCMD | TPM_NONOTIFY,
            pt.x, pt.y, 0, hwnd, None
        )
        user32.DestroyMenu(hmenu)
        if cmd == 1:
            self.after(0, self.deiconify)
            self.after(0, self.lift)
        elif cmd == 2:
            self.after(0, self._full_exit)