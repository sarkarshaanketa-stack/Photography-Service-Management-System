"""Cyberpunk visual theme, ttk styles, and custom HUD widgets for Tkinter."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

PALETTE = {
    "bg_void": "#06080F",
    "bg_panel": "#0B101E",
    "bg_card": "#11182B",
    "bg_input": "#070B14",
    "bg_hover": "#1A2540",
    "cyan": "#00F0FF",
    "cyan_dim": "#0A4F63",
    "magenta": "#FF007F",
    "magenta_dim": "#610A39",
    "yellow": "#FFE600",
    "green": "#00FF9F",
    "purple": "#9D4EDD",
    "red": "#FF4D6D",
    "text": "#E6F1FF",
    "text_dim": "#7F8EA8",
    "border": "#1B2A4A",
}

FONTS = {
    "title": ("Consolas", 16, "bold"),
    "subtitle": ("Consolas", 9, "bold"),
    "heading": ("Consolas", 11, "bold"),
    "kpi": ("Consolas", 18, "bold"),
    "body": ("Segoe UI", 10),
    "body_bold": ("Segoe UI", 10, "bold"),
    "mono": ("Consolas", 9),
    "mono_bold": ("Consolas", 9, "bold"),
}


def apply_cyberpunk_style(root: tk.Tk) -> None:
    """Configure ttk theme and dark cyberpunk colors across widgets."""
    root.configure(bg=PALETTE["bg_void"])
    style = ttk.Style(root)
    style.theme_use("clam")

    style.configure(
        "Cyber.Treeview",
        background=PALETTE["bg_card"],
        foreground=PALETTE["text"],
        fieldbackground=PALETTE["bg_card"],
        borderwidth=0,
        rowheight=30,
        font=FONTS["body"],
    )
    style.map(
        "Cyber.Treeview",
        background=[("selected", PALETTE["cyan_dim"])],
        foreground=[("selected", "#FFFFFF")],
    )
    style.configure(
        "Cyber.Treeview.Heading",
        background="#0E172D",
        foreground=PALETTE["cyan"],
        borderwidth=1,
        relief="flat",
        font=FONTS["mono_bold"],
        padding=(8, 6),
    )
    style.map(
        "Cyber.Treeview.Heading",
        background=[("active", "#152342")],
    )

    style.configure(
        "Cyber.Vertical.TScrollbar",
        background=PALETTE["bg_card"],
        troughcolor=PALETTE["bg_void"],
        bordercolor=PALETTE["border"],
        arrowcolor=PALETTE["cyan"],
        gripcount=0,
    )
    style.configure(
        "Cyber.Horizontal.TScrollbar",
        background=PALETTE["bg_card"],
        troughcolor=PALETTE["bg_void"],
        bordercolor=PALETTE["border"],
        arrowcolor=PALETTE["cyan"],
        gripcount=0,
    )
    style.configure(
        "TCombobox",
        fieldbackground=PALETTE["bg_input"],
        background=PALETTE["bg_card"],
        foreground=PALETTE["text"],
        arrowcolor=PALETTE["cyan"],
        bordercolor=PALETTE["cyan_dim"],
        lightcolor=PALETTE["bg_input"],
        darkcolor=PALETTE["bg_input"],
    )
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", PALETTE["bg_input"])],
        foreground=[("readonly", PALETTE["text"])],
        selectbackground=[("readonly", PALETTE["cyan_dim"])],
        selectforeground=[("readonly", "#FFFFFF")],
    )


def make_cyber_button(
    parent: tk.Widget,
    text: str,
    command,
    accent: str = "cyan",
    width: int | None = None,
    padx: int = 12,
    pady: int = 6,
) -> tk.Button:
    """Create a sharp neon-styled flat button with hover glow."""
    if accent == "magenta":
        bg = PALETTE["magenta"]
        fg = "#FFFFFF"
        hover_bg = "#FF3399"
        border = "#FF66B2"
    elif accent == "yellow":
        bg = PALETTE["yellow"]
        fg = "#05070E"
        hover_bg = "#FFF04D"
        border = "#FFF599"
    elif accent == "danger":
        bg = "#2A0B18"
        fg = PALETTE["red"]
        hover_bg = "#4A1026"
        border = PALETTE["red"]
    elif accent == "outline":
        bg = PALETTE["bg_panel"]
        fg = PALETTE["cyan"]
        hover_bg = "#13213D"
        border = PALETTE["cyan"]
    else:
        bg = PALETTE["cyan"]
        fg = "#040812"
        hover_bg = "#4DF4FF"
        border = "#8CF8FF"

    btn = tk.Button(
        parent,
        text=text,
        command=command,
        bg=bg,
        fg=fg,
        activebackground=hover_bg,
        activeforeground=fg,
        relief="flat",
        bd=0,
        highlightthickness=1,
        highlightbackground=border,
        highlightcolor=border,
        cursor="hand2",
        font=FONTS["mono_bold"],
        padx=padx,
        pady=pady,
    )
    if width:
        btn.configure(width=width)

    btn.bind("<Enter>", lambda _e: btn.configure(bg=hover_bg))
    btn.bind("<Leave>", lambda _e: btn.configure(bg=bg))
    return btn


class CyberKpiCard(tk.Frame):
    """Neon-accented KPI readout card for the Command HUD."""

    def __init__(self, parent: tk.Widget, title: str, accent_color: str) -> None:
        super().__init__(
            parent,
            bg=PALETTE["bg_card"],
            highlightthickness=1,
            highlightbackground=accent_color,
        )
        stripe = tk.Frame(self, bg=accent_color, width=5)
        stripe.pack(side="left", fill="y")

        body = tk.Frame(self, bg=PALETTE["bg_card"], padx=14, pady=10)
        body.pack(side="left", fill="both", expand=True)

        tk.Label(
            body,
            text=title.upper(),
            bg=PALETTE["bg_card"],
            fg=PALETTE["text_dim"],
            font=FONTS["mono"],
            anchor="w",
        ).pack(fill="x")

        self.value_lbl = tk.Label(
            body,
            text="--",
            bg=PALETTE["bg_card"],
            fg="#FFFFFF",
            font=FONTS["kpi"],
            anchor="w",
        )
        self.value_lbl.pack(fill="x", pady=(4, 2))

        self.sub_lbl = tk.Label(
            body,
            text="",
            bg=PALETTE["bg_card"],
            fg=accent_color,
            font=FONTS["mono"],
            anchor="w",
        )
        self.sub_lbl.pack(fill="x")

    def set_data(self, value: str, subtext: str) -> None:
        self.value_lbl.configure(text=value)
        self.sub_lbl.configure(text=subtext)


def style_entry(widget: tk.Entry | tk.Text) -> None:
    """Apply consistent cyberpunk input styling."""
    widget.configure(
        bg=PALETTE["bg_input"],
        fg=PALETTE["text"],
        insertbackground=PALETTE["cyan"],
        relief="flat",
        highlightthickness=1,
        highlightbackground=PALETTE["cyan_dim"],
        highlightcolor=PALETTE["magenta"],
        font=FONTS["body"],
    )
