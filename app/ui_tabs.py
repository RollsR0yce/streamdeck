# -*- coding: utf-8 -*-
from __future__ import annotations
"""
ui_tabs.py
──────────
Visų tab'ų kūrimo funkcijos.
Visi tekstai naudoja app.T[] – pilnas 3 kalbų palaikymas.
"""

import math
import os
import subprocess
import customtkinter as ctk

from constants import (
    BG_DARK, BG_PANEL, BG_CARD, BG_ROW, BG_ROW_ALT,
    ACCENT, ACCENT_DARK, SUCCESS, DANGER, WARNING,
    TEXT_PRI, TEXT_SEC, TEXT_DIM, BORDER,
    APP_VERSION,
)
from widgets import (
    SectionLabel, StyledEntry, StyledCombo,
    StyledButton, DangerButton, SettingsToggleRow,
    MultiAudioSelector,
)


# ── Mygtukai ──────────────────────────────────────────────────────────────
def build_buttons_tab(app) -> None:
    tab = app.tabs.tab(app.T["tab_buttons"])
    tab.configure(fg_color="transparent")

    scroll = ctk.CTkScrollableFrame(
        tab, fg_color="transparent",
        scrollbar_button_color=BORDER,
        scrollbar_button_hover_color=ACCENT,
    )
    scroll.pack(fill="both", expand=True, padx=4, pady=4)

    # Hint eilutė
    hint = ctk.CTkFrame(scroll, fg_color=BG_CARD, corner_radius=8)
    hint.pack(fill="x", padx=4, pady=(4, 10))
    ctk.CTkLabel(
        hint,
        text=app.T["key_multi_hint"],
        font=("Segoe UI", 11),
        text_color=TEXT_SEC,
        wraplength=600,
        justify="left",
    ).pack(padx=14, pady=10, anchor="w")

    app.btn_configs = {}

    from widgets import MultiKeyBind
    from constants import DEFAULT_APPS

    for i in range(10):
        row_bg = BG_ROW if i % 2 == 0 else BG_ROW_ALT
        row = ctk.CTkFrame(scroll, fg_color=row_bg, corner_radius=8, height=48)
        row.pack(fill="x", pady=3, padx=4)
        row.pack_propagate(False)

        inner = ctk.CTkFrame(row, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=12, pady=6)

        ctk.CTkLabel(inner, text="⋮⋮", font=("Segoe UI", 14),
                     text_color=TEXT_DIM, width=20).pack(side="left", padx=(0, 8))
        ctk.CTkLabel(inner, text=f"{app.T['button']} {i + 1}",
                     font=("Segoe UI", 13, "bold"),
                     text_color=TEXT_PRI, width=90).pack(side="left")

        # Multi-action popup mygtukas (vietoje combo)
        action_widget = MultiKeyBind(
            inner,
            choices=list(DEFAULT_APPS.keys()),
            lang=app.T,
        )
        action_widget.pack(side="left", fill="x", expand=True, padx=(0, 8))

        # Custom klavišo laukelis dešinėje
        custom_entry = StyledEntry(
            inner,
            placeholder_text=app.T["key_ph"],
            width=160,
        )
        custom_entry.pack(side="left")

        app.btn_configs[f"B{i}"] = (action_widget, custom_entry)


# ── Garsas ────────────────────────────────────────────────────────────────
def build_audio_tab(app) -> None:
    from constants import AUDIO_PRESETS, AUDIO_PRESETS_MAP

    tab = app.tabs.tab(app.T["tab_audio"])
    tab.configure(fg_color="transparent")

    scroll = ctk.CTkScrollableFrame(
        tab, fg_color="transparent",
        scrollbar_button_color=BORDER,
        scrollbar_button_hover_color=ACCENT,
    )
    scroll.pack(fill="both", expand=True, padx=4, pady=4)

    hint = ctk.CTkFrame(scroll, fg_color=BG_CARD, corner_radius=8)
    hint.pack(fill="x", padx=4, pady=(4, 10))
    ctk.CTkLabel(
        hint,
        text=app.T["audio_hint"],
        font=("Segoe UI", 11),
        text_color=TEXT_SEC,
        wraplength=600,
        justify="left",
    ).pack(padx=14, pady=10, anchor="w")

    app.slider_selectors = {}

    for i in range(5):
        row_bg = BG_ROW if i % 2 == 0 else BG_ROW_ALT
        row = ctk.CTkFrame(scroll, fg_color=row_bg, corner_radius=8, height=56)
        row.pack(fill="x", pady=3, padx=4)
        row.pack_propagate(False)

        inner = ctk.CTkFrame(row, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=12, pady=10)

        ctk.CTkLabel(inner, text="⋮⋮", font=("Segoe UI", 14),
                     text_color=TEXT_DIM, width=20).pack(side="left", padx=(0, 8))
        ctk.CTkLabel(inner, text="🎚", font=("Segoe UI", 14),
                     width=24).pack(side="left", padx=(0, 8))
        ctk.CTkLabel(inner, text=f"{app.T['knob']} {i + 1}",
                     font=("Segoe UI", 13, "bold"),
                     text_color=TEXT_PRI, width=100).pack(side="left")

        selector = MultiAudioSelector(
            inner,
            presets=AUDIO_PRESETS,
            presets_map=AUDIO_PRESETS_MAP,
            lang=app.T,
        )
        default = AUDIO_PRESETS[i] if i < len(AUDIO_PRESETS) else AUDIO_PRESETS[0]
        selector.set_targets([default])
        selector.pack(side="left", fill="x", expand=True, padx=(0, 4))
        app.slider_selectors[i] = selector


# ── Nuorodos ──────────────────────────────────────────────────────────────
def build_shortcuts_tab(app) -> None:
    tab = app.tabs.tab(app.T["tab_shortcuts"])
    tab.configure(fg_color="transparent")

    card = ctk.CTkFrame(tab, fg_color=BG_CARD,
                        corner_radius=12, border_color=BORDER, border_width=1)
    card.pack(fill="both", expand=True, padx=20, pady=20)

    inner = ctk.CTkFrame(card, fg_color="transparent")
    inner.pack(fill="x", padx=30, pady=30)

    ctk.CTkLabel(inner, text=app.T["app_name_lbl"],
                 font=("Segoe UI", 12), text_color=TEXT_SEC).pack(anchor="w", pady=(0, 4))
    app.new_app_name = StyledEntry(inner, placeholder_text=app.T["app_name_ph"], height=38)
    app.new_app_name.pack(fill="x", pady=(0, 16))

    ctk.CTkLabel(inner, text=app.T["app_path_lbl"],
                 font=("Segoe UI", 12), text_color=TEXT_SEC).pack(anchor="w", pady=(0, 4))
    app.new_app_path = StyledEntry(inner, placeholder_text=app.T["app_path_ph"], height=38)
    app.new_app_path.pack(fill="x", pady=(0, 20))

    StyledButton(inner, text=app.T["add_shortcut"],
                 command=app.save_custom_app, width=180).pack(anchor="w")


# ── Profiliai ─────────────────────────────────────────────────────────────
def build_profiles_tab(app) -> None:
    tab = app.tabs.tab(app.T["tab_profiles"])
    tab.configure(fg_color="transparent")

    cols = ctk.CTkFrame(tab, fg_color="transparent")
    cols.pack(fill="both", expand=True, padx=16, pady=16)
    cols.grid_columnconfigure(0, weight=1)
    cols.grid_columnconfigure(1, weight=1)
    cols.grid_rowconfigure(0, weight=1)

    # ── Išsaugojimo kortelė ──────────────────────────────────────
    save_card = ctk.CTkFrame(cols, fg_color=BG_CARD,
                              corner_radius=12, border_color=BORDER, border_width=1)
    save_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
    save_inner = ctk.CTkFrame(save_card, fg_color="transparent")
    save_inner.pack(fill="both", expand=True, padx=24, pady=24)

    ctk.CTkLabel(save_inner, text=app.T["save_tab"],
                 font=("Segoe UI", 18, "bold"),
                 text_color=TEXT_PRI).pack(anchor="w", pady=(0, 4))
    ctk.CTkLabel(save_inner, text=app.T["save_desc"],
                 font=("Segoe UI", 11), text_color=TEXT_SEC,
                 wraplength=220, justify="left").pack(anchor="w", pady=(0, 20))

    ctk.CTkLabel(save_inner, text=app.T["profile_name_lbl"],
                 font=("Segoe UI", 11), text_color=TEXT_SEC).pack(anchor="w", pady=(0, 4))
    app.save_name_entry = StyledEntry(
        save_inner, placeholder_text=app.T["profile_name_ph"], height=38)
    app.save_name_entry.pack(fill="x", pady=(0, 16))

    app.save_status = ctk.CTkLabel(save_inner, text="",
                                    font=("Segoe UI", 11), text_color=SUCCESS)
    app.save_status.pack(anchor="w", pady=(0, 8))
    StyledButton(save_inner, text=app.T["save_btn"],
                 command=app.save_profile, height=40).pack(fill="x")

    # ── Įkėlimo kortelė ─────────────────────────────────────────
    load_card = ctk.CTkFrame(cols, fg_color=BG_CARD,
                              corner_radius=12, border_color=BORDER, border_width=1)
    load_card.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
    load_inner = ctk.CTkFrame(load_card, fg_color="transparent")
    load_inner.pack(fill="both", expand=True, padx=24, pady=24)

    ctk.CTkLabel(load_inner, text=app.T["load_tab"],
                 font=("Segoe UI", 18, "bold"),
                 text_color=TEXT_PRI).pack(anchor="w", pady=(0, 4))
    ctk.CTkLabel(load_inner, text=app.T["load_desc"],
                 font=("Segoe UI", 11), text_color=TEXT_SEC,
                 wraplength=220, justify="left").pack(anchor="w", pady=(0, 20))

    ctk.CTkLabel(load_inner, text=app.T["saved_profiles_lbl"],
                 font=("Segoe UI", 11), text_color=TEXT_SEC).pack(anchor="w", pady=(0, 4))

    profile_names = list(app.profiles.keys()) or [app.T["no_profiles"]]
    app.load_profile_menu = ctk.CTkOptionMenu(
        load_inner,
        values=profile_names,
        fg_color=BG_ROW, button_color=BORDER,
        button_hover_color=ACCENT,
        dropdown_fg_color=BG_CARD,
        dropdown_hover_color=BG_ROW,
        text_color=TEXT_PRI,
        font=("Segoe UI", 12),
        dynamic_resizing=False,
        height=38,
    )
    app.load_profile_menu.pack(fill="x", pady=(0, 16))

    app.load_status = ctk.CTkLabel(load_inner, text="",
                                    font=("Segoe UI", 11), text_color=SUCCESS)
    app.load_status.pack(anchor="w", pady=(0, 8))

    btn_row = ctk.CTkFrame(load_inner, fg_color="transparent")
    btn_row.pack(fill="x")
    StyledButton(btn_row, text=app.T["load_btn"],
                 command=app.load_profile,
                 height=40).pack(side="left", fill="x", expand=True, padx=(0, 6))
    DangerButton(btn_row, text=app.T["delete_btn"],
                 command=app.delete_profile,
                 height=40, width=80).pack(side="left")


# ── Nustatymai ────────────────────────────────────────────────────────────
def build_settings_tab(app) -> None:
    tab = app.tabs.tab(app.T["tab_settings"])
    tab.configure(fg_color="transparent")

    scroll = ctk.CTkScrollableFrame(
        tab, fg_color="transparent",
        scrollbar_button_color=BORDER,
        scrollbar_button_hover_color=ACCENT,
    )
    scroll.pack(fill="both", expand=True, padx=4, pady=4)

    # ── Paleidimas ir fonas ──────────────────────────────────────
    sec1 = ctk.CTkFrame(scroll, fg_color=BG_CARD,
                        corner_radius=12, border_color=BORDER, border_width=1)
    sec1.pack(fill="x", padx=16, pady=(16, 12))
    s1 = ctk.CTkFrame(sec1, fg_color="transparent")
    s1.pack(fill="x", padx=24, pady=20)

    ctk.CTkLabel(s1, text=app.T["settings_startup"],
                 font=("Segoe UI", 16, "bold"), text_color=TEXT_PRI).pack(anchor="w")
    ctk.CTkLabel(s1, text=app.T["settings_startup_desc"],
                 font=("Segoe UI", 11), text_color=TEXT_SEC).pack(anchor="w", pady=(2, 16))

    SettingsToggleRow(
        s1, icon="🚀",
        title=app.T["open_on_startup"],
        description=app.T["open_on_startup_desc"],
        variable=app.startup_var,
        command=app._toggle_startup,
    ).pack(fill="x", pady=(0, 8))

    SettingsToggleRow(
        s1, icon="🔌",
        title=app.T["auto_connect"],
        description=app.T["auto_connect_desc"],
        variable=app.autocon_var,
        command=app._toggle_autoconnect,
    ).pack(fill="x", pady=(0, 8))

    SettingsToggleRow(
        s1, icon="📥",
        title=app.T["run_bg"],
        description=app.T["run_bg_desc"],
        variable=app.bg_var,
        command=app._toggle_background,
    ).pack(fill="x", pady=(0, 8))

    SettingsToggleRow(
        s1, icon="🔄",
        title=app.T["settings_invert"],
        description=app.T["settings_invert_desc"],
        variable=app.invert_var,
        command=app._toggle_knob_invert,
    ).pack(fill="x")

    # ── Apie ────────────────────────────────────────────────────
    sec2 = ctk.CTkFrame(scroll, fg_color=BG_CARD,
                        corner_radius=12, border_color=BORDER, border_width=1)
    sec2.pack(fill="x", padx=16, pady=(0, 16))
    s2 = ctk.CTkFrame(sec2, fg_color="transparent")
    s2.pack(fill="x", padx=24, pady=20)

    ctk.CTkLabel(s2, text=app.T["settings_about"],
                 font=("Segoe UI", 16, "bold"),
                 text_color=TEXT_PRI).pack(anchor="w", pady=(0, 12))

    # Versija
    info_row = ctk.CTkFrame(s2, fg_color=BG_ROW, corner_radius=8)
    info_row.pack(fill="x")
    info_inner = ctk.CTkFrame(info_row, fg_color="transparent")
    info_inner.pack(fill="x", padx=16, pady=14)

    left = ctk.CTkFrame(info_inner, fg_color="transparent")
    left.pack(side="left", fill="x", expand=True)
    ctk.CTkLabel(left, text="Stream Deck Controller",
                 font=("Segoe UI", 13, "bold"), text_color=TEXT_PRI).pack(anchor="w")
    ctk.CTkLabel(left, text=f"Version {APP_VERSION}",
                 font=("Segoe UI", 11), text_color=TEXT_SEC).pack(anchor="w", pady=(2, 0))

    app.update_btn = ctk.CTkButton(
        info_inner, text=app.T["check_updates"],
        fg_color=BG_CARD, hover_color=BG_PANEL,
        text_color=TEXT_PRI, border_color=BORDER, border_width=1,
        font=("Segoe UI", 11), height=32, corner_radius=6, width=200,
        command=app._manual_check_update,
    )
    app.update_btn.pack(side="right")

    # Duomenų aplankas
    from storage import get_data_dir

    folder_row = ctk.CTkFrame(s2, fg_color=BG_ROW, corner_radius=8)
    folder_row.pack(fill="x", pady=(8, 0))
    folder_inner = ctk.CTkFrame(folder_row, fg_color="transparent")
    folder_inner.pack(fill="x", padx=16, pady=12)

    folder_left = ctk.CTkFrame(folder_inner, fg_color="transparent")
    folder_left.pack(side="left", fill="x", expand=True)
    ctk.CTkLabel(folder_left, text=app.T["data_folder_lbl"],
                 font=("Segoe UI", 12, "bold"), text_color=TEXT_PRI).pack(anchor="w")
    ctk.CTkLabel(folder_left, text=get_data_dir(),
                 font=("Segoe UI", 10), text_color=TEXT_SEC).pack(anchor="w", pady=(2, 0))

    def open_folder():
        path = get_data_dir()
        os.makedirs(path, exist_ok=True)
        subprocess.Popen(f'explorer "{path}"')

    ctk.CTkButton(
        folder_inner, text=app.T["data_folder_open"],
        fg_color=BG_CARD, hover_color=BG_PANEL,
        text_color=TEXT_PRI, border_color=BORDER, border_width=1,
        font=("Segoe UI", 11), height=32, corner_radius=6, width=100,
        command=open_folder,
    ).pack(side="right")


# ── Spalvų rinkiklis ──────────────────────────────────────────────────────
def open_color_picker(app) -> None:
    T = app.T
    popup = ctk.CTkToplevel(app)
    popup.title(T["color_picker_title"])
    popup.geometry("320x360")
    popup.configure(fg_color=BG_DARK)
    popup.resizable(False, False)
    popup.grab_set()

    ctk.CTkLabel(popup, text=T["color_picker_lbl"],
                 font=("Segoe UI", 14, "bold"),
                 text_color=TEXT_PRI).pack(pady=(18, 10))

    SIZE = 220
    canvas = ctk.CTkCanvas(popup, width=SIZE, height=SIZE,
                            bg=BG_DARK, highlightthickness=0)
    canvas.pack()

    from tkinter import PhotoImage
    photo = PhotoImage(width=SIZE, height=SIZE)
    cx, cy, r = SIZE // 2, SIZE // 2, SIZE // 2 - 4

    rows = []
    for y in range(SIZE):
        row = []
        for x in range(SIZE):
            dx, dy = x - cx, y - cy
            dist = math.sqrt(dx * dx + dy * dy)
            if dist <= r:
                hue = (math.atan2(-dy, dx) / (2 * math.pi)) % 1.0
                sat = dist / r
                h = hue * 6
                i = int(h)
                f = h - i
                p, q, t = 1 - sat, 1 - sat * f, 1 - sat * (1 - f)
                rgb_map = [
                    (1, t, p), (q, 1, p), (p, 1, t),
                    (p, q, 1), (t, p, 1), (1, p, q),
                ]
                rv, gv, bv = rgb_map[i % 6]
                row.append(f"#{int(rv*255):02x}{int(gv*255):02x}{int(bv*255):02x}")
            else:
                row.append(BG_DARK)
        rows.append("{" + " ".join(row) + "}")
    photo.put(" ".join(rows))
    canvas.create_image(0, 0, anchor="nw", image=photo)
    canvas._photo = photo

    swatch = ctk.CTkFrame(popup, width=60, height=24,
                          corner_radius=6, fg_color="#ffffff")
    swatch.pack(pady=8)
    swatch.pack_propagate(False)

    picked = {"r": 255, "g": 255, "b": 255}

    def on_click(event):
        dx, dy = event.x - cx, event.y - cy
        dist = math.sqrt(dx * dx + dy * dy)
        if dist > r:
            return
        hue = (math.atan2(-dy, dx) / (2 * math.pi)) % 1.0
        sat = dist / r
        h = hue * 6
        i = int(h)
        f = h - i
        p, q, t = 1 - sat, 1 - sat * f, 1 - sat * (1 - f)
        rgb_map = [
            (1, t, p), (q, 1, p), (p, 1, t),
            (p, q, 1), (t, p, 1), (1, p, q),
        ]
        rv, gv, bv = rgb_map[i % 6]
        ri, gi, bi = int(rv * 255), int(gv * 255), int(bv * 255)
        picked.update({"r": ri, "g": gi, "b": bi})
        swatch.configure(fg_color=f"#{ri:02x}{gi:02x}{bi:02x}")

    canvas.bind("<Button-1>",  on_click)
    canvas.bind("<B1-Motion>", on_click)

    def apply_color():
        if app.ser and app.ser.is_open:
            app.ser.write(f"C{picked['r']},{picked['g']},{picked['b']}\n".encode())
        popup.destroy()

    StyledButton(popup, text=T["color_apply"],
                 command=apply_color, width=120).pack(pady=6)