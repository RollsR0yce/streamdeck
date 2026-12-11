# -*- coding: utf-8 -*-
from __future__ import annotations
"""
widgets.py
──────────
Pakartotinai naudojami custom CustomTkinter komponentai.
Visi stiliai pagrįsti constants.py spalvų palete.

Importuojama iš: ui_tabs.py, app.py
"""

import customtkinter as ctk
from PIL import Image, ImageDraw
from constants import (
    BG_ROW, BG_CARD, BG_PANEL, BG_DARK,
    ACCENT, ACCENT_DARK, DANGER,
    TEXT_PRI, TEXT_SEC, TEXT_DIM,
    BORDER, BORDER_LIT,
)


class SectionLabel(ctk.CTkLabel):
    """Mažas antraštinis užrašas sekcijai (pvz. 'CONNECTION', 'RGB MODE')."""

    def __init__(self, parent, text: str, **kw):
        super().__init__(
            parent, text=text,
            font=("Segoe UI", 10, "bold"),
            text_color=TEXT_SEC,
            **kw,
        )


class StyledEntry(ctk.CTkEntry):
    """Vienodos stilistikos įvesties laukelis."""

    def __init__(self, parent, **kw):
        kw.setdefault("fg_color",                BG_ROW)
        kw.setdefault("border_color",            BORDER)
        kw.setdefault("border_width",            1)
        kw.setdefault("text_color",              TEXT_PRI)
        kw.setdefault("placeholder_text_color",  TEXT_DIM)
        kw.setdefault("font",                    ("Segoe UI", 12))
        super().__init__(parent, **kw)


class StyledCombo(ctk.CTkComboBox):
    """Vienodos stilistikos išskleidžiamas sąrašas."""

    def __init__(self, parent, **kw):
        kw.setdefault("fg_color",             BG_ROW)
        kw.setdefault("border_color",         BORDER)
        kw.setdefault("border_width",         1)
        kw.setdefault("text_color",           TEXT_PRI)
        kw.setdefault("button_color",         BORDER)
        kw.setdefault("button_hover_color",   ACCENT)
        kw.setdefault("dropdown_fg_color",    BG_CARD)
        kw.setdefault("dropdown_hover_color", BG_ROW)
        kw.setdefault("dropdown_text_color",  TEXT_PRI)
        kw.setdefault("font",                 ("Segoe UI", 12))
        super().__init__(parent, **kw)


class StyledButton(ctk.CTkButton):
    """Pagrindinis mygtukas (mėlynas akcento spalvos)."""

    def __init__(self, parent, **kw):
        kw.setdefault("fg_color",      ACCENT)
        kw.setdefault("hover_color",   ACCENT_DARK)
        kw.setdefault("text_color",    "#ffffff")
        kw.setdefault("font",          ("Segoe UI", 12, "bold"))
        kw.setdefault("corner_radius", 6)
        kw.setdefault("height",        36)
        super().__init__(parent, **kw)


class DangerButton(ctk.CTkButton):
    """Pavojingas mygtukas (pvz. „Ištrinti") – raudonas stilius."""

    def __init__(self, parent, **kw):
        kw.setdefault("fg_color",      "#2d1a1a")
        kw.setdefault("hover_color",   "#3d2020")
        kw.setdefault("text_color",    DANGER)
        kw.setdefault("border_color",  "#4a2020")
        kw.setdefault("border_width",  1)
        kw.setdefault("font",          ("Segoe UI", 12, "bold"))
        kw.setdefault("corner_radius", 6)
        kw.setdefault("height",        36)
        super().__init__(parent, **kw)


class LanguageSelector(ctk.CTkFrame):
    """
    Kalbos pasirinkimo mygtukas su vėliavėle – paspaudus atsidaro
    sąrašas (overlay tame pačiame lange, ne atskiras OS langas) su
    vėliavėlėmis ir varnele prie pasirinktos kalbos.
    """

    NAMES = {
        "EN": "English", "LT": "Lietuvių", "RU": "Русский",
        "DE": "Deutsch", "FR": "Français", "IT": "Italiano",
        "ES": "Español", "PL": "Polski", "PT": "Português",
        "ZH": "中文", "UA": "Українська",
    }
    ORDER = ["EN", "LT", "RU", "DE", "FR", "IT", "ES", "PL", "PT", "ZH", "UA"]

    def __init__(self, parent, current: str, on_select, **kw):
        kw.setdefault("fg_color", "transparent")
        super().__init__(parent, **kw)

        self._current   = current
        self._on_select = on_select
        self._overlay   = None
        self._flags     = {code: self._make_flag(code) for code in self.ORDER}

        self._btn = ctk.CTkButton(
            self,
            text=self._label_text(self._current),
            image=self._flags[self._current],
            compound="left",
            fg_color=BG_ROW, hover_color=BG_CARD,
            text_color=TEXT_PRI, border_color=BORDER, border_width=1,
            font=("Segoe UI", 12), anchor="w",
            height=32, corner_radius=8,
            command=self._toggle_overlay,
        )
        self._btn.pack(fill="x")

    def _label_text(self, code: str) -> str:
        return f"  {self.NAMES[code]}   ▾"

    _H_STRIPES = {
        "LT": ["#FDB913", "#006A44", "#C1272D"],
        "RU": ["#FFFFFF", "#0039A6", "#D52B1E"],
        "DE": ["#000000", "#DD0000", "#FFCE00"],
        "PL": ["#FFFFFF", "#DC143C"],
        "UA": ["#0057B7", "#FFD700"],
    }
    _V_STRIPES = {
        "FR": ["#0055A4", "#FFFFFF", "#EF4135"],
        "IT": ["#008C45", "#F4F5F0", "#CD212A"],
        "PT": ["#046A38", "#DA020E"],
    }

    @classmethod
    def _make_flag(cls, code: str):
        w, h = 22, 14

        if code in cls._H_STRIPES:
            colors = cls._H_STRIPES[code]
            img = Image.new("RGB", (w, h))
            d = ImageDraw.Draw(img)
            n = len(colors)
            for i, c in enumerate(colors):
                y0 = round(h * i / n)
                y1 = round(h * (i + 1) / n)
                d.rectangle([0, y0, w, y1], fill=c)

        elif code in cls._V_STRIPES:
            colors = cls._V_STRIPES[code]
            img = Image.new("RGB", (w, h))
            d = ImageDraw.Draw(img)
            n = len(colors)
            for i, c in enumerate(colors):
                x0 = round(w * i / n)
                x1 = round(w * (i + 1) / n)
                d.rectangle([x0, 0, x1, h], fill=c)

        elif code == "ES":
            img = Image.new("RGB", (w, h))
            d = ImageDraw.Draw(img)
            d.rectangle([0, 0, w, round(h * 0.25)], fill="#AA151B")
            d.rectangle([0, round(h * 0.25), w, round(h * 0.75)], fill="#F1BF00")
            d.rectangle([0, round(h * 0.75), w, h], fill="#AA151B")

        elif code == "ZH":
            import math
            img = Image.new("RGB", (w, h), "#DE2910")
            d = ImageDraw.Draw(img)
            cx, cy, r = w * 0.22, h * 0.32, h * 0.22
            pts = []
            for i in range(5):
                ang = -math.pi / 2 + i * (2 * math.pi / 5)
                pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
                ang2 = ang + math.pi / 5
                pts.append((cx + r * 0.4 * math.cos(ang2), cy + r * 0.4 * math.sin(ang2)))
            d.polygon(pts, fill="#FFDE00")

        else:  # EN -> GB (simplified Union Jack)
            img = Image.new("RGB", (w, h), "#012169")
            d = ImageDraw.Draw(img)
            d.line([(0, 0), (w, h)], fill="#FFFFFF", width=5)
            d.line([(0, h), (w, 0)], fill="#FFFFFF", width=5)
            d.line([(0, 0), (w, h)], fill="#C8102E", width=2)
            d.line([(0, h), (w, 0)], fill="#C8102E", width=2)
            d.rectangle([0, h // 2 - 3, w, h // 2 + 3], fill="#FFFFFF")
            d.rectangle([w // 2 - 3, 0, w // 2 + 3, h], fill="#FFFFFF")
            d.rectangle([0, h // 2 - 1, w, h // 2 + 1], fill="#C8102E")
            d.rectangle([w // 2 - 1, 0, w // 2 + 1, h], fill="#C8102E")

        return ctk.CTkImage(light_image=img, dark_image=img, size=(w, h))

    def _toggle_overlay(self) -> None:
        if self._overlay is not None:
            self._close_overlay()
        else:
            self._open_overlay()

    def _open_overlay(self) -> None:
        root = self.winfo_toplevel()
        self.update_idletasks()

        x = self._btn.winfo_rootx() - root.winfo_rootx()
        y = self._btn.winfo_rooty() - root.winfo_rooty() + self._btn.winfo_height() + 4
        w = self._btn.winfo_width()
        h = len(self.ORDER) * 36 + 8

        overlay = ctk.CTkFrame(root, width=w, height=h, fg_color=BG_CARD,
                               corner_radius=8, border_color=BORDER_LIT, border_width=1)
        overlay.place(x=x, y=y)
        overlay.pack_propagate(False)

        for code in self.ORDER:
            checked = "   ✓" if code == self._current else ""
            ctk.CTkButton(
                overlay,
                text=f"  {self.NAMES[code]}{checked}",
                image=self._flags[code], compound="left", anchor="w",
                fg_color="transparent", hover_color=BG_ROW,
                text_color=TEXT_PRI,
                font=("Segoe UI", 12), height=32, corner_radius=6,
                command=lambda c=code: self._select(c),
            ).pack(fill="x", padx=3, pady=2)

        overlay.lift()
        self._overlay = overlay
        root.bind_all("<Button-1>", self._on_global_click, add="+")

    def _on_global_click(self, event) -> None:
        if self._overlay is None:
            return
        w = event.widget
        while w is not None:
            if w in (self._btn, self._overlay):
                return
            w = getattr(w, "master", None)
        self._close_overlay()

    def _close_overlay(self) -> None:
        if self._overlay is not None:
            self._overlay.destroy()
            self._overlay = None
        try:
            self.winfo_toplevel().unbind_all("<Button-1>")
        except Exception:
            pass

    def _select(self, code: str) -> None:
        self._current = code
        self._btn.configure(text=self._label_text(code), image=self._flags[code])
        self._close_overlay()
        self._on_select(code)


class SettingsToggleRow(ctk.CTkFrame):
    """
    Nustatymų eilutė su:  [ikona]  [pavadinimas + aprašymas]  [jungiklis]

    Naudojimas:
        SettingsToggleRow(
            parent,
            icon="🚀",
            title="Paleisti su Windows",
            description="Automatiškai paleidžia...",
            variable=my_bool_var,
            command=my_callback,
        ).pack(fill="x")
    """

    def __init__(
        self,
        parent,
        icon: str,
        title: str,
        description: str,
        variable: ctk.BooleanVar,
        command=None,
        **kw,
    ):
        kw.setdefault("fg_color",      BG_ROW)
        kw.setdefault("corner_radius", 8)
        super().__init__(parent, **kw)

        inner = ctk.CTkFrame(self, fg_color="transparent")
        inner.pack(fill="x", padx=16, pady=14)

        # Ikona
        ctk.CTkLabel(
            inner, text=icon,
            font=("Segoe UI", 18),
            text_color=ACCENT, width=28,
        ).pack(side="left", padx=(0, 12))

        # Tekstas
        txt = ctk.CTkFrame(inner, fg_color="transparent")
        txt.pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(
            txt, text=title,
            font=("Segoe UI", 13, "bold"),
            text_color=TEXT_PRI, anchor="w",
        ).pack(anchor="w")
        ctk.CTkLabel(
            txt, text=description,
            font=("Segoe UI", 11),
            text_color=TEXT_SEC, anchor="w", justify="left",
        ).pack(anchor="w", pady=(1, 0))

        # Jungiklis
        ctk.CTkSwitch(
            inner, text="",
            variable=variable,
            command=command,
            progress_color=ACCENT,
            button_color="#ffffff",
            button_hover_color="#ffffff",
            fg_color=BG_CARD,
            width=44,
        ).pack(side="right")


class MultiAudioSelector(ctk.CTkFrame):
    """
    Garso pasirinkimo widget'as su mygtuku kuris atidaro popup langą.
    Leidžia pasirinkti KELIS tikslus vienu potenciometru.
    Visi tekstai per lang= žodyną (app.T).
    """

    def __init__(self, parent, presets: list, presets_map: dict, lang: dict, **kw):
        kw.setdefault("fg_color", "transparent")
        super().__init__(parent, **kw)

        self._presets     = presets
        self._presets_map = presets_map
        self._lang        = lang
        self._selected    = [presets[0]] if presets else []

        self._btn = ctk.CTkButton(
            self,
            text=self._label_text(),
            fg_color=BG_ROW,
            hover_color=BG_CARD,
            text_color=TEXT_PRI,
            border_color=BORDER,
            border_width=1,
            font=("Segoe UI", 11),
            height=32,
            corner_radius=6,
            anchor="w",
            command=self._open_popup,
        )
        self._btn.pack(fill="x")

    def _label_text(self) -> str:
        if not self._selected:
            return self._lang.get("audio_none", "— none —")
        if len(self._selected) == 1:
            return self._selected[0]
        return f"{self._selected[0]}  +{len(self._selected)-1}"

    def get_targets(self) -> list:
        return [self._presets_map.get(d, d) for d in self._selected]

    def set_targets(self, targets: list) -> None:
        reverse = {v: k for k, v in self._presets_map.items()}
        new_selected = []
        for t in targets:
            if t in self._presets:
                new_selected.append(t)
            elif t in reverse:
                new_selected.append(reverse[t])
        self._selected = new_selected if new_selected else ([self._presets[0]] if self._presets else [])
        self._btn.configure(text=self._label_text())

    def _open_popup(self) -> None:
        L = self._lang
        popup = ctk.CTkToplevel(self)
        popup.title(L.get("audio_popup_title", "Select programs"))
        popup.geometry("300x420")
        popup.configure(fg_color=BG_DARK)
        popup.resizable(False, True)
        popup.grab_set()

        ctk.CTkLabel(
            popup, text=L.get("audio_popup_lbl", "Control with one knob:"),
            font=("Segoe UI", 12, "bold"),
            text_color=TEXT_PRI,
        ).pack(padx=16, pady=(16, 8), anchor="w")

        scroll = ctk.CTkScrollableFrame(
            popup, fg_color=BG_PANEL,
            scrollbar_button_color=BORDER,
            scrollbar_button_hover_color=ACCENT,
        )
        scroll.pack(fill="both", expand=True, padx=12, pady=(0, 8))

        vars_ = {}
        for preset in self._presets:
            var = ctk.BooleanVar(value=(preset in self._selected))
            vars_[preset] = var
            ctk.CTkCheckBox(
                scroll,
                text=preset,
                variable=var,
                font=("Segoe UI", 12),
                text_color=TEXT_PRI,
                fg_color=ACCENT,
                hover_color=ACCENT_DARK,
                border_color=BORDER,
                checkmark_color="#ffffff",
            ).pack(anchor="w", padx=12, pady=3)

        def apply():
            self._selected = [p for p, v in vars_.items() if v.get()]
            if not self._selected:
                self._selected = [self._presets[0]]
            self._btn.configure(text=self._label_text())
            popup.destroy()

        ctk.CTkButton(
            popup, text=L.get("audio_confirm", "✓  Confirm"),
            fg_color=ACCENT, hover_color=ACCENT_DARK,
            text_color="#fff",
            font=("Segoe UI", 12, "bold"),
            height=36, corner_radius=6,
            command=apply,
        ).pack(fill="x", padx=12, pady=(0, 12))


class MultiKeyBind(ctk.CTkFrame):
    """
    Mygtuko klavišų pasirinkimas per checkboxų popup – lygiai kaip MultiAudioSelector.
    """

    def __init__(self, parent, choices: list, lang: dict, **kw):
        kw.setdefault("fg_color", "transparent")
        super().__init__(parent, **kw)

        self._choices  = choices
        self._lang     = lang
        self._selected = []

        self._btn = ctk.CTkButton(
            self,
            text=self._label_text(),
            fg_color=BG_ROW,
            hover_color=BG_CARD,
            text_color=TEXT_PRI,
            border_color=BORDER,
            border_width=1,
            font=("Segoe UI", 11),
            height=32,
            corner_radius=6,
            anchor="w",
            command=self._open_popup,
        )
        self._btn.pack(fill="x")

    def _label_text(self) -> str:
        if not self._selected:
            return self._lang.get("key_none", "— not set —")
        if len(self._selected) == 1:
            return self._selected[0]
        return f"{self._selected[0]}  +{len(self._selected)-1}"

    def get(self) -> str:
        """Grąžina pasirinkimų eilutę suderinimui su senu kodu."""
        return ", ".join(self._selected)

    def get_keys(self) -> list:
        return list(self._selected)

    def set_keys(self, keys: list) -> None:
        self._selected = [k for k in keys if k and k in self._choices or True]
        self._btn.configure(text=self._label_text())

    # Suderinami su senu _apply_profile kodu
    def delete(self, a, b) -> None:
        self._selected = []
        self._btn.configure(text=self._label_text())

    def insert(self, idx, text: str) -> None:
        if text.strip():
            self._selected = [t.strip() for t in text.split(",") if t.strip()]
            self._btn.configure(text=self._label_text())

    def _open_popup(self) -> None:
        L = self._lang
        popup = ctk.CTkToplevel(self)
        popup.title(L.get("key_popup_title", "Select actions"))
        popup.geometry("320x520")
        popup.configure(fg_color=BG_DARK)
        popup.resizable(False, True)
        popup.grab_set()

        ctk.CTkLabel(
            popup,
            text=L.get("key_popup_lbl", "Actions for this button:"),
            font=("Segoe UI", 12, "bold"),
            text_color=TEXT_PRI,
        ).pack(padx=16, pady=(16, 8), anchor="w")

        # ── Checkboxai ────────────────────────────────────────────
        scroll = ctk.CTkScrollableFrame(
            popup, fg_color=BG_PANEL,
            scrollbar_button_color=BORDER,
            scrollbar_button_hover_color=ACCENT,
        )
        scroll.pack(fill="both", expand=True, padx=12, pady=(0, 4))

        vars_ = {}
        for opt in self._choices:
            var = ctk.BooleanVar(value=(opt in self._selected))
            vars_[opt] = var
            ctk.CTkCheckBox(
                scroll,
                text=opt,
                variable=var,
                font=("Segoe UI", 12),
                text_color=TEXT_PRI,
                fg_color=ACCENT,
                hover_color=ACCENT_DARK,
                border_color=BORDER,
                checkmark_color="#ffffff",
            ).pack(anchor="w", padx=12, pady=3)

        # ── Custom klavišo laukelis (fiksuotas apačioje) ──────────
        bottom = ctk.CTkFrame(popup, fg_color="transparent")
        bottom.pack(fill="x", padx=12, pady=(4, 12))

        ctk.CTkFrame(bottom, height=1, fg_color=BORDER).pack(fill="x", pady=(0, 8))

        ctk.CTkLabel(
            bottom,
            text=L.get("key_custom_lbl", "Or type a custom key (e.g. ctrl+c):"),
            font=("Segoe UI", 11),
            text_color=TEXT_SEC,
        ).pack(anchor="w", pady=(0, 4))

        existing_custom = ", ".join(
            s for s in self._selected if s not in self._choices
        )
        custom_entry = StyledEntry(
            bottom,
            placeholder_text=L.get("key_multi_ph", "e.g. ctrl+c, win+d"),
            height=34,
        )
        if existing_custom:
            custom_entry.insert(0, existing_custom)
        custom_entry.pack(fill="x", pady=(0, 8))

        # ── Patvirtinimo mygtukas – visada matomas apačioje ───────
        def apply():
            chosen = [o for o, v in vars_.items() if v.get()]
            custom_raw = custom_entry.get().strip()
            if custom_raw:
                for k in custom_raw.split(","):
                    k = k.strip()
                    if k and k not in chosen:
                        chosen.append(k)
            self._selected = chosen if chosen else []
            self._btn.configure(text=self._label_text())
            popup.destroy()

        ctk.CTkButton(
            bottom,
            text=L.get("audio_confirm", "✓  Confirm"),
            fg_color=ACCENT, hover_color=ACCENT_DARK,
            text_color="#fff",
            font=("Segoe UI", 12, "bold"),
            height=38, corner_radius=6,
            command=apply,
        ).pack(fill="x")