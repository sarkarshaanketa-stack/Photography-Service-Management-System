"""Cyberpunk Tkinter desktop frontend for Photography Service Management System (PSMS)."""

from __future__ import annotations

import sys
import tkinter as tk
import webbrowser
from datetime import date
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Any, Callable

from psms_backend import BOOKING_STATUSES, PSMSBackend, ROLES
from theme import (
    FONTS,
    PALETTE,
    CyberKpiCard,
    apply_cyberpunk_style,
    make_cyber_button,
    style_entry,
)


def get_web_index_path() -> Path:
    """Resolve web/index.html in source and PyInstaller frozen modes."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / "web" / "index.html"  # type: ignore[attr-defined]
    return Path(__file__).resolve().parent / "web" / "index.html"


class CyberFormDialog(tk.Toplevel):
    """Modal cyberpunk form dialog with inline plain-language validation."""

    def __init__(
        self,
        parent: tk.Widget,
        title: str,
        fields: list[dict[str, Any]],
        on_submit: Callable[[dict[str, Any]], None],
        initial: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(parent)
        self.title(title)
        self.configure(bg=PALETTE["bg_panel"])
        self.resizable(False, False)
        self.transient(parent.winfo_toplevel())
        self.grab_set()

        self.saved = False
        self._on_submit = on_submit
        self._fields = fields
        self._vars: dict[str, Any] = {}
        initial = initial or {}

        header = tk.Frame(self, bg=PALETTE["bg_void"], padx=18, pady=12)
        header.pack(fill="x")
        tk.Label(
            header,
            text=f"// {title.upper()}",
            bg=PALETTE["bg_void"],
            fg=PALETTE["cyan"],
            font=FONTS["heading"],
        ).pack(anchor="w")

        body = tk.Frame(self, bg=PALETTE["bg_panel"], padx=18, pady=12)
        body.pack(fill="both", expand=True)

        for row_idx, f in enumerate(fields):
            key = f["key"]
            label = f["label"]
            ftype = f.get("type", "text")
            val = initial.get(key, f.get("default", ""))

            tk.Label(
                body,
                text=label.upper(),
                bg=PALETTE["bg_panel"],
                fg=PALETTE["text_dim"],
                font=FONTS["mono"],
                anchor="w",
            ).grid(row=row_idx, column=0, sticky="w", pady=6, padx=(0, 14))

            if ftype == "select":
                choices = f.get("choices", [])
                var = tk.StringVar(value=str(val if val not in (None, "") else (choices[0] if choices else "")))
                cb = ttk.Combobox(body, textvariable=var, values=choices, state="readonly", width=36)
                cb.grid(row=row_idx, column=1, sticky="ew", pady=6)
                if f.get("on_change"):
                    cb.bind("<<ComboboxSelected>>", lambda _e, fn=f["on_change"], v=var: fn(v.get(), self._vars))
                self._vars[key] = ("select", var, f.get("value_map"))
            elif ftype == "textarea":
                txt = tk.Text(body, width=38, height=3)
                style_entry(txt)
                txt.insert("1.0", str(val or ""))
                txt.grid(row=row_idx, column=1, sticky="ew", pady=6)
                self._vars[key] = ("textarea", txt, None)
            else:
                var = tk.StringVar(value="" if val is None else str(val))
                ent = tk.Entry(body, textvariable=var, width=39, show="*" if f.get("secret") else "")
                style_entry(ent)
                if f.get("readonly"):
                    ent.configure(state="readonly", readonlybackground=PALETTE["bg_card"])
                ent.grid(row=row_idx, column=1, sticky="ew", pady=6, ipady=4)
                self._vars[key] = ("text", var, None)

        self.error_var = tk.StringVar(value="")
        tk.Label(
            self,
            textvariable=self.error_var,
            bg=PALETTE["bg_panel"],
            fg=PALETTE["red"],
            font=FONTS["mono"],
            wraplength=460,
            justify="left",
            padx=18,
        ).pack(fill="x", pady=(0, 4))

        footer = tk.Frame(self, bg=PALETTE["bg_panel"], padx=18, pady=12)
        footer.pack(fill="x")
        make_cyber_button(footer, "CANCEL", self.destroy, accent="outline").pack(side="right", padx=(8, 0))
        make_cyber_button(footer, "SAVE", self._handle_save, accent="magenta").pack(side="right")

        self.update_idletasks()
        px = parent.winfo_rootx() + max(0, (parent.winfo_width() - self.winfo_width()) // 2)
        py = parent.winfo_rooty() + max(0, (parent.winfo_height() - self.winfo_height()) // 2)
        self.geometry(f"+{max(30, px)}+{max(30, py)}")
        self.wait_window(self)

    def _handle_save(self) -> None:
        out: dict[str, Any] = {}
        for f in self._fields:
            key = f["key"]
            kind, widget_or_var, vmap = self._vars[key]
            raw = widget_or_var.get("1.0", "end").strip() if kind == "textarea" else widget_or_var.get().strip()
            if f.get("required") and not raw:
                self.error_var.set(f"Error: {f['label']} is required.")
                return
            if vmap is not None:
                out[key] = vmap[raw]
            elif f.get("cast") == "float":
                try:
                    out[key] = float(raw or 0)
                except ValueError:
                    self.error_var.set(f"Error: {f['label']} must be a valid number.")
                    return
            else:
                out[key] = raw
        try:
            self._on_submit(out)
            self.saved = True
            self.destroy()
        except Exception as exc:
            self.error_var.set(f"Error: {exc}")


class PSMSDesktopApp:
    """Role-based Cyberpunk Tkinter Application for PSMS."""

    def __init__(self, backend: PSMSBackend | None = None) -> None:
        self.backend = backend or PSMSBackend()
        self.session: dict[str, Any] | None = None

        self.root = tk.Tk()
        self.root.title("CYBERLENS PSMS // Photography Service Management System")
        self.root.geometry("1280x800")
        self.root.minsize(1024, 720)
        apply_cyberpunk_style(self.root)

        self._nav_buttons: dict[str, tk.Button] = {}
        self._page_builders: dict[str, Callable[[], None]] = {}
        self._status_var = tk.StringVar(value="PSMS READY // OFFLINE SQLITE EDITION")
        self.content: tk.Frame | None = None

        self.show_login_screen()

    def run(self) -> None:
        self.root.mainloop()

    def _clear_root(self) -> None:
        for child in self.root.winfo_children():
            child.destroy()

    def _open_web_edition(self) -> None:
        web_index = get_web_index_path()
        if web_index.is_file():
            webbrowser.open(web_index.as_uri())
            self._status_var.set(f"> Opened Web Edition: {web_index}")
        else:
            messagebox.showerror("Missing Web Assets", f"Could not locate {web_index}")

    # ================= LOGIN & CLIENT REGISTRATION (FR-1.x) =================
    def show_login_screen(self) -> None:
        self.session = None
        self._clear_root()

        outer = tk.Frame(self.root, bg=PALETTE["bg_void"])
        outer.pack(fill="both", expand=True)

        banner = tk.Frame(outer, bg=PALETTE["bg_panel"], pady=18, highlightthickness=1, highlightbackground=PALETTE["cyan_dim"])
        banner.pack(fill="x")
        tk.Label(
            banner,
            text="CYBERLENS // PHOTOGRAPHY SERVICE MANAGEMENT SYSTEM",
            bg=PALETTE["bg_panel"],
            fg=PALETTE["cyan"],
            font=FONTS["title"],
        ).pack()
        tk.Label(
            banner,
            text="ROLE-BASED ACCESS CONTROL  |  SQLITE OFFLINE ENGINE  |  ISO 8601 SCHEDULER",
            bg=PALETTE["bg_panel"],
            fg=PALETTE["magenta"],
            font=FONTS["subtitle"],
        ).pack(pady=(4, 0))

        center = tk.Frame(outer, bg=PALETTE["bg_void"])
        center.pack(expand=True)

        card = tk.Frame(
            center,
            bg=PALETTE["bg_panel"],
            padx=28,
            pady=24,
            highlightthickness=1,
            highlightbackground=PALETTE["cyan"],
            width=520,
        )
        card.pack(padx=20, pady=20)

        mode_bar = tk.Frame(card, bg=PALETTE["bg_panel"])
        mode_bar.pack(fill="x", pady=(0, 14))

        form_container = tk.Frame(card, bg=PALETTE["bg_panel"])
        form_container.pack(fill="both", expand=True)

        def render_login() -> None:
            for w in form_container.winfo_children():
                w.destroy()

            tk.Label(
                form_container,
                text="SIGN IN TO STUDIO TERMINAL",
                bg=PALETTE["bg_panel"],
                fg=PALETTE["cyan"],
                font=FONTS["heading"],
                anchor="w",
            ).pack(fill="x", pady=(0, 10))

            role_var = tk.StringVar(value="Admin")
            user_var = tk.StringVar()
            pass_var = tk.StringVar()
            err_var = tk.StringVar()

            grid = tk.Frame(form_container, bg=PALETTE["bg_panel"])
            grid.pack(fill="x")

            tk.Label(grid, text="ROLE", bg=PALETTE["bg_panel"], fg=PALETTE["text_dim"], font=FONTS["mono"]).grid(row=0, column=0, sticky="w", pady=6, padx=(0, 14))
            role_cb = ttk.Combobox(grid, textvariable=role_var, values=list(ROLES), state="readonly", width=32)
            role_cb.grid(row=0, column=1, sticky="ew", pady=6)

            tk.Label(grid, text="USERNAME", bg=PALETTE["bg_panel"], fg=PALETTE["text_dim"], font=FONTS["mono"]).grid(row=1, column=0, sticky="w", pady=6, padx=(0, 14))
            u_ent = tk.Entry(grid, textvariable=user_var, width=35)
            style_entry(u_ent)
            u_ent.grid(row=1, column=1, sticky="ew", pady=6, ipady=5)

            tk.Label(grid, text="PASSWORD", bg=PALETTE["bg_panel"], fg=PALETTE["text_dim"], font=FONTS["mono"]).grid(row=2, column=0, sticky="w", pady=6, padx=(0, 14))
            p_ent = tk.Entry(grid, textvariable=pass_var, width=35, show="*")
            style_entry(p_ent)
            p_ent.grid(row=2, column=1, sticky="ew", pady=6, ipady=5)

            tk.Label(
                form_container,
                textvariable=err_var,
                bg=PALETTE["bg_panel"],
                fg=PALETTE["red"],
                font=FONTS["mono"],
                wraplength=440,
                justify="left",
            ).pack(fill="x", pady=(8, 4))

            def do_login(_event=None) -> None:
                try:
                    self.session = self.backend.authenticate(role_var.get(), user_var.get(), pass_var.get())
                    self.show_portal_shell()
                except Exception as exc:
                    err_var.set(f"Error: {exc}")

            p_ent.bind("<Return>", do_login)
            make_cyber_button(form_container, "AUTHENTICATE", do_login, accent="magenta", pady=8).pack(fill="x", pady=(6, 10))

            demo = tk.Frame(form_container, bg=PALETTE["bg_card"], padx=12, pady=10, highlightthickness=1, highlightbackground=PALETTE["border"])
            demo.pack(fill="x", pady=(6, 0))
            tk.Label(
                demo,
                text="DEMO ACCOUNTS:  Admin (admin / admin123)  |  Client (client1 / client123)  |  Photographer (photo1 / photo123)",
                bg=PALETTE["bg_card"],
                fg=PALETTE["yellow"],
                font=FONTS["mono"],
                wraplength=430,
                justify="left",
            ).pack(anchor="w")

        def render_register() -> None:
            for w in form_container.winfo_children():
                w.destroy()

            tk.Label(
                form_container,
                text="CLIENT SELF-REGISTRATION",
                bg=PALETTE["bg_panel"],
                fg=PALETTE["magenta"],
                font=FONTS["heading"],
                anchor="w",
            ).pack(fill="x", pady=(0, 10))

            fields = [
                ("FULL NAME *", "name", False),
                ("EMAIL *", "email", False),
                ("PHONE", "phone", False),
                ("ADDRESS", "address", False),
                ("USERNAME (MIN 3) *", "username", False),
                ("PASSWORD (MIN 4) *", "password", True),
            ]
            vars_map: dict[str, tk.StringVar] = {}
            grid = tk.Frame(form_container, bg=PALETTE["bg_panel"])
            grid.pack(fill="x")

            for idx, (lbl, key, secret) in enumerate(fields):
                tk.Label(grid, text=lbl, bg=PALETTE["bg_panel"], fg=PALETTE["text_dim"], font=FONTS["mono"]).grid(row=idx, column=0, sticky="w", pady=5, padx=(0, 12))
                v = tk.StringVar()
                ent = tk.Entry(grid, textvariable=v, width=34, show="*" if secret else "")
                style_entry(ent)
                ent.grid(row=idx, column=1, sticky="ew", pady=5, ipady=4)
                vars_map[key] = v

            err_var = tk.StringVar()
            tk.Label(
                form_container,
                textvariable=err_var,
                bg=PALETTE["bg_panel"],
                fg=PALETTE["red"],
                font=FONTS["mono"],
                wraplength=440,
                justify="left",
            ).pack(fill="x", pady=(8, 4))

            def do_register() -> None:
                try:
                    self.session = self.backend.register_client(
                        full_name=vars_map["name"].get(),
                        email=vars_map["email"].get(),
                        username=vars_map["username"].get(),
                        password=vars_map["password"].get(),
                        phone=vars_map["phone"].get(),
                        address=vars_map["address"].get(),
                    )
                    self.show_portal_shell()
                except Exception as exc:
                    err_var.set(f"Error: {exc}")

            make_cyber_button(form_container, "CREATE CLIENT ACCOUNT & SIGN IN", do_register, accent="cyan", pady=8).pack(fill="x", pady=(6, 0))

        make_cyber_button(mode_bar, "LOGIN", render_login, accent="cyan", pady=5).pack(side="left", expand=True, fill="x", padx=(0, 6))
        make_cyber_button(mode_bar, "CLIENT REGISTER", render_register, accent="outline", pady=5).pack(side="left", expand=True, fill="x")
        make_cyber_button(card, "OPEN WEB EDITION (HTML/CSS/JS)", self._open_web_edition, accent="outline", pady=5).pack(side="bottom", fill="x", pady=(12, 0))

        render_login()

    # ================= PORTAL SHELL (RBAC) =================
    def show_portal_shell(self) -> None:
        assert self.session is not None
        self._clear_root()
        role = self.session["role"]

        topbar = tk.Frame(self.root, bg=PALETTE["bg_panel"], height=64, highlightthickness=1, highlightbackground=PALETTE["cyan_dim"])
        topbar.pack(side="top", fill="x")
        topbar.pack_propagate(False)

        brand = tk.Frame(topbar, bg=PALETTE["bg_panel"], padx=18)
        brand.pack(side="left", fill="y")
        tk.Label(brand, text="CYBERLENS // PSMS", bg=PALETTE["bg_panel"], fg=PALETTE["cyan"], font=FONTS["title"]).pack(anchor="w", pady=(8, 0))
        tk.Label(
            brand,
            text=f"ACTIVE ROLE: {role.upper()}  |  USER: {self.session['display_name']} ({self.session['username']})",
            bg=PALETTE["bg_panel"],
            fg=PALETTE["magenta"],
            font=FONTS["subtitle"],
        ).pack(anchor="w")

        top_right = tk.Frame(topbar, bg=PALETTE["bg_panel"], padx=18)
        top_right.pack(side="right", fill="y")
        make_cyber_button(top_right, "LOGOUT", self.show_login_screen, accent="danger", pady=5).pack(side="right", pady=14, padx=(8, 0))
        make_cyber_button(top_right, "WEB EDITION", self._open_web_edition, accent="outline", pady=5).pack(side="right", pady=14)

        middle = tk.Frame(self.root, bg=PALETTE["bg_void"])
        middle.pack(side="top", fill="both", expand=True)

        sidebar = tk.Frame(middle, bg=PALETTE["bg_panel"], width=220, highlightthickness=1, highlightbackground=PALETTE["border"])
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        tk.Label(
            sidebar,
            text=f"{role.upper()} PORTAL",
            bg=PALETTE["bg_panel"],
            fg=PALETTE["text_dim"],
            font=FONTS["mono_bold"],
            padx=16,
            pady=14,
            anchor="w",
        ).pack(fill="x")

        self.content = tk.Frame(middle, bg=PALETTE["bg_void"], padx=18, pady=16)
        self.content.pack(side="left", fill="both", expand=True)

        statusbar = tk.Frame(self.root, bg="#04060B", height=26)
        statusbar.pack(side="bottom", fill="x")
        tk.Label(statusbar, textvariable=self._status_var, bg="#04060B", fg=PALETTE["cyan"], font=FONTS["mono"], padx=14, anchor="w").pack(fill="both", expand=True)

        if role == "Admin":
            nav = [
                ("admin_dashboard", "01 // DASHBOARD", self._build_admin_dashboard),
                ("admin_bookings", "02 // BOOKINGS", self._build_admin_bookings),
                ("admin_clients", "03 // CLIENTS", self._build_admin_clients),
                ("admin_packages", "04 // PACKAGES", self._build_admin_packages),
                ("admin_photographers", "05 // PHOTOGRAPHERS", self._build_admin_photographers),
            ]
        elif role == "Client":
            nav = [
                ("client_home", "01 // HOME & PACKAGES", self._build_client_home),
                ("client_book", "02 // BOOK A SESSION", self._build_client_book),
                ("client_bookings", "03 // MY BOOKINGS", self._build_client_bookings),
            ]
        else:
            nav = [
                ("photo_home", "01 // MY OVERVIEW", self._build_photographer_home),
                ("photo_schedule", "02 // MY SCHEDULE", self._build_photographer_schedule),
            ]

        self._nav_buttons.clear()
        self._page_builders = {k: fn for k, _, fn in nav}
        for key, label, _fn in nav:
            btn = tk.Button(
                sidebar,
                text=label,
                command=lambda k=key: self.show_page(k),
                bg=PALETTE["bg_panel"],
                fg=PALETTE["text"],
                activebackground=PALETTE["bg_hover"],
                activeforeground=PALETTE["cyan"],
                relief="flat",
                bd=0,
                anchor="w",
                padx=16,
                pady=11,
                cursor="hand2",
                font=FONTS["mono_bold"],
            )
            btn.pack(fill="x", pady=2, padx=8)
            self._nav_buttons[key] = btn

        self.show_page(nav[0][0])

    def show_page(self, page_key: str) -> None:
        if page_key not in self._page_builders or self.content is None:
            return
        for k, btn in self._nav_buttons.items():
            if k == page_key:
                btn.configure(bg=PALETTE["bg_card"], fg=PALETTE["cyan"], highlightthickness=1, highlightbackground=PALETTE["cyan"])
            else:
                btn.configure(bg=PALETTE["bg_panel"], fg=PALETTE["text"], highlightthickness=0)

        for w in self.content.winfo_children():
            w.destroy()
        self._page_builders[page_key]()

    def _create_tree(self, parent: tk.Widget, columns: list[tuple[str, str, int]]) -> ttk.Treeview:
        wrap = tk.Frame(parent, bg=PALETTE["bg_card"], highlightthickness=1, highlightbackground=PALETTE["cyan_dim"])
        wrap.pack(fill="both", expand=True)
        tree = ttk.Treeview(wrap, columns=[c[0] for c in columns], show="headings", style="Cyber.Treeview")
        vsb = ttk.Scrollbar(wrap, orient="vertical", command=tree.yview, style="Cyber.Vertical.TScrollbar")
        hsb = ttk.Scrollbar(wrap, orient="horizontal", command=tree.xview, style="Cyber.Horizontal.TScrollbar")
        tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        for cid, heading, width in columns:
            tree.heading(cid, text=heading)
            tree.column(cid, width=width, minwidth=60, anchor="w")
        tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        wrap.grid_rowconfigure(0, weight=1)
        wrap.grid_columnconfigure(0, weight=1)
        tree.tag_configure("odd", background="#0D1324")
        tree.tag_configure("even", background="#121A30")
        return tree

    @staticmethod
    def _selected_id(tree: ttk.Treeview) -> int | None:
        sel = tree.selection()
        return int(sel[0]) if sel else None

    # ================= ADMIN DASHBOARD (FR-7.1, 7.2, 7.3) =================
    def _build_admin_dashboard(self) -> None:
        assert self.content is not None
        dash = self.backend.get_admin_dashboard()
        s = dash["stats"]

        kpi_row = tk.Frame(self.content, bg=PALETTE["bg_void"])
        kpi_row.pack(fill="x", pady=(0, 14))
        for idx in range(5):
            kpi_row.grid_columnconfigure(idx, weight=1, uniform="kpi")

        cards = [
            ("Clients", str(s["clients_count"]), "Registered profiles", PALETTE["cyan"]),
            ("Bookings", str(s["bookings_count"]), "Total studio records", PALETTE["purple"]),
            ("Upcoming Shoots", str(s["upcoming_shoots"]), "Pending / Confirmed", PALETTE["magenta"]),
            ("Revenue Collected", f"${s['revenue_collected']:,.2f}", "Paid deposits & fees", PALETTE["green"]),
            ("Outstanding Balance", f"${s['outstanding_balance']:,.2f}", "Remaining due", PALETTE["yellow"]),
        ]
        for idx, (title, val, sub, color) in enumerate(cards):
            c = CyberKpiCard(kpi_row, title, color)
            c.set_data(val, sub)
            c.grid(row=0, column=idx, sticky="nsew", padx=(0 if idx == 0 else 8, 0))

        panel = tk.Frame(self.content, bg=PALETTE["bg_panel"], padx=14, pady=12, highlightthickness=1, highlightbackground=PALETTE["cyan_dim"])
        panel.pack(fill="both", expand=True)

        hdr = tk.Frame(panel, bg=PALETTE["bg_panel"])
        hdr.pack(fill="x", pady=(0, 10))
        tk.Label(hdr, text="UPCOMING PENDING & CONFIRMED SHOOTS", bg=PALETTE["bg_panel"], fg=PALETTE["cyan"], font=FONTS["heading"]).pack(side="left")

        def export_csv() -> None:
            path = filedialog.asksaveasfilename(
                title="Export Bookings to CSV",
                defaultextension=".csv",
                initialfile=f"psms_bookings_{date.today().isoformat()}.csv",
                filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
            )
            if not path:
                return
            try:
                count = self.backend.export_bookings_csv(path)
                self._status_var.set(f"> Exported {count} bookings to {path}")
                messagebox.showinfo("CSV Export Complete", f"Exported {count} bookings to:\n{path}")
            except Exception as exc:
                messagebox.showerror("Export Failed", str(exc))

        make_cyber_button(hdr, "EXPORT BOOKINGS CSV", export_csv, accent="magenta", pady=4).pack(side="right")

        tree = self._create_tree(
            panel,
            [
                ("id", "ID", 50),
                ("date", "DATE", 100),
                ("time", "TIME", 70),
                ("client", "CLIENT", 150),
                ("package", "PACKAGE", 180),
                ("photographer", "PHOTOGRAPHER", 150),
                ("location", "LOCATION", 180),
                ("status", "STATUS", 100),
                ("balance", "BALANCE", 95),
            ],
        )
        for i, b in enumerate(dash["upcoming"]):
            tree.insert(
                "",
                "end",
                iid=str(b["id"]),
                values=(
                    b["id"],
                    b["shoot_date"],
                    b["start_time"],
                    b["client_name"],
                    b["package_name"],
                    b["photographer_name"],
                    b["location"],
                    b["status"],
                    f"${b['balance']:,.2f}",
                ),
                tags=("even" if i % 2 == 0 else "odd",),
            )
        self._status_var.set("> Admin Dashboard loaded")

    # ================= ADMIN BOOKINGS (FR-4.x) =================
    def _build_admin_bookings(self) -> None:
        assert self.content is not None
        toolbar = tk.Frame(self.content, bg=PALETTE["bg_panel"], padx=12, pady=10, highlightthickness=1, highlightbackground=PALETTE["cyan_dim"])
        toolbar.pack(fill="x", pady=(0, 12))
        tk.Label(toolbar, text="BOOKING & SCHEDULING", bg=PALETTE["bg_panel"], fg=PALETTE["cyan"], font=FONTS["heading"]).pack(side="left", padx=(0, 12))

        search_var = tk.StringVar()
        status_var = tk.StringVar(value="All")
        ent = tk.Entry(toolbar, textvariable=search_var, width=22)
        style_entry(ent)
        ent.pack(side="left", padx=4, ipady=4)

        cb = ttk.Combobox(toolbar, textvariable=status_var, values=["All", *BOOKING_STATUSES], state="readonly", width=13)
        cb.pack(side="left", padx=6)

        tree = self._create_tree(
            self.content,
            [
                ("id", "ID", 45),
                ("client", "CLIENT", 135),
                ("package", "PACKAGE", 160),
                ("photog", "PHOTOGRAPHER", 135),
                ("date", "DATE", 95),
                ("time", "TIME", 65),
                ("location", "LOCATION", 160),
                ("total", "TOTAL", 85),
                ("paid", "PAID", 85),
                ("bal", "BALANCE", 85),
                ("status", "STATUS", 95),
            ],
        )
        cache: dict[int, dict[str, Any]] = {}

        def load_rows() -> None:
            rows = self.backend.list_bookings(status=status_var.get(), query=search_var.get())
            tree.delete(*tree.get_children())
            cache.clear()
            for i, b in enumerate(rows):
                cache[b["id"]] = b
                tree.insert(
                    "",
                    "end",
                    iid=str(b["id"]),
                    values=(
                        b["id"],
                        b["client_name"],
                        b["package_name"],
                        b["photographer_name"],
                        b["shoot_date"],
                        b["start_time"],
                        b["location"],
                        f"${b['total_amount']:,.2f}",
                        f"${b['paid_amount']:,.2f}",
                        f"${b['balance']:,.2f}",
                        b["status"],
                    ),
                    tags=("even" if i % 2 == 0 else "odd",),
                )

        def open_dialog(existing: dict[str, Any] | None = None) -> None:
            clients = self.backend.list_clients()
            packages = self.backend.list_packages()
            photogs = self.backend.list_photographers()
            if not clients or not packages or not photogs:
                messagebox.showerror("Missing Prerequisites", "Ensure at least one client, package, and photographer exist.")
                return

            client_map = {f"{c['id']}: {c['name']}": c["id"] for c in clients}
            pkg_map = {f"{p['id']}: {p['name']} (${p['price']:.2f}, {p['duration_hours']}h)": p["id"] for p in packages}
            photog_map = {f"{ph['id']}: {ph['name']}": ph["id"] for ph in photogs}

            init_c = next((k for k, v in client_map.items() if existing and v == existing["client_id"]), next(iter(client_map)))
            init_p = next((k for k, v in pkg_map.items() if existing and v == existing["package_id"]), next(iter(pkg_map)))
            init_ph = next((k for k, v in photog_map.items() if existing and v == existing["photographer_id"]), next(iter(photog_map)))

            def on_pkg_change(selected_label: str, vars_dict: dict[str, Any]) -> None:
                pid = pkg_map[selected_label]
                pkg = next((x for x in packages if x["id"] == pid), None)
                if pkg and "total_preview" in vars_dict:
                    vars_dict["total_preview"][1].set(f"${pkg['price']:.2f} ({pkg['duration_hours']} hrs)")

            init_pkg_obj = next((x for x in packages if x["id"] == pkg_map[init_p]), packages[0])
            fields = [
                {"key": "client_id", "label": "Client", "type": "select", "choices": list(client_map.keys()), "value_map": client_map, "default": init_c},
                {"key": "package_id", "label": "Package", "type": "select", "choices": list(pkg_map.keys()), "value_map": pkg_map, "default": init_p, "on_change": on_pkg_change},
                {"key": "total_preview", "label": "Calculated Total", "readonly": True, "default": f"${init_pkg_obj['price']:.2f} ({init_pkg_obj['duration_hours']} hrs)"},
                {"key": "photographer_id", "label": "Photographer", "type": "select", "choices": list(photog_map.keys()), "value_map": photog_map, "default": init_ph},
                {"key": "shoot_date", "label": "Date (YYYY-MM-DD)", "required": True, "default": existing["shoot_date"] if existing else date.today().isoformat()},
                {"key": "start_time", "label": "Start Time (HH:MM)", "required": True, "default": existing["start_time"] if existing else "16:00"},
                {"key": "location", "label": "Location", "required": True, "default": existing["location"] if existing else ""},
                {"key": "status", "label": "Status", "type": "select", "choices": list(BOOKING_STATUSES), "default": existing["status"] if existing else "Confirmed"},
                {"key": "paid_amount", "label": "Paid Amount ($)", "cast": "float", "default": existing["paid_amount"] if existing else 0.0},
            ]

            def submit(data: dict[str, Any]) -> None:
                if existing:
                    self.backend.update_booking(
                        booking_id=existing["id"],
                        client_id=data["client_id"],
                        package_id=data["package_id"],
                        photographer_id=data["photographer_id"],
                        shoot_date=data["shoot_date"],
                        start_time=data["start_time"],
                        location=data["location"],
                        status=data["status"],
                        paid_amount=data["paid_amount"],
                    )
                else:
                    self.backend.create_booking(
                        client_id=data["client_id"],
                        package_id=data["package_id"],
                        photographer_id=data["photographer_id"],
                        shoot_date=data["shoot_date"],
                        start_time=data["start_time"],
                        location=data["location"],
                        status=data["status"],
                        paid_amount=data["paid_amount"],
                    )

            dlg = CyberFormDialog(self.root, "Edit Booking" if existing else "New Booking", fields, submit)
            if dlg.saved:
                load_rows()
                self._status_var.set("> Booking saved")

        def delete_selected() -> None:
            bid = self._selected_id(tree)
            if not bid:
                messagebox.showinfo("Select", "Select a booking first.")
                return
            if messagebox.askyesno("Confirm Delete", f"Delete booking #{bid}?"):
                self.backend.delete_booking(bid)
                load_rows()
                self._status_var.set(f"> Deleted booking #{bid}")

        make_cyber_button(toolbar, "FILTER", load_rows, accent="outline", pady=4).pack(side="left", padx=4)
        make_cyber_button(toolbar, "DELETE", delete_selected, accent="danger", pady=4).pack(side="right", padx=4)
        make_cyber_button(toolbar, "EDIT", lambda: open_dialog(cache[self._selected_id(tree)]) if self._selected_id(tree) in cache else messagebox.showinfo("Select", "Select a booking first."), accent="outline", pady=4).pack(side="right", padx=4)
        make_cyber_button(toolbar, "+ NEW BOOKING", lambda: open_dialog(None), accent="magenta", pady=4).pack(side="right", padx=4)

        cb.bind("<<ComboboxSelected>>", lambda _e: load_rows())
        ent.bind("<Return>", lambda _e: load_rows())
        load_rows()

    # ================= ADMIN CLIENTS (FR-2.x) =================
    def _build_admin_clients(self) -> None:
        assert self.content is not None
        toolbar = tk.Frame(self.content, bg=PALETTE["bg_panel"], padx=12, pady=10, highlightthickness=1, highlightbackground=PALETTE["cyan_dim"])
        toolbar.pack(fill="x", pady=(0, 12))
        tk.Label(toolbar, text="CLIENT MANAGEMENT", bg=PALETTE["bg_panel"], fg=PALETTE["cyan"], font=FONTS["heading"]).pack(side="left", padx=(0, 12))

        q_var = tk.StringVar()
        ent = tk.Entry(toolbar, textvariable=q_var, width=26)
        style_entry(ent)
        ent.pack(side="left", padx=4, ipady=4)

        tree = self._create_tree(
            self.content,
            [
                ("id", "ID", 50),
                ("name", "NAME", 180),
                ("phone", "PHONE", 140),
                ("email", "EMAIL", 210),
                ("address", "ADDRESS", 260),
                ("bookings", "BOOKINGS", 90),
            ],
        )
        cache: dict[int, dict[str, Any]] = {}

        def load_rows() -> None:
            rows = self.backend.list_clients(q_var.get())
            tree.delete(*tree.get_children())
            cache.clear()
            for i, c in enumerate(rows):
                cache[c["id"]] = c
                tree.insert("", "end", iid=str(c["id"]), values=(c["id"], c["name"], c["phone"], c["email"], c["address"], c["booking_count"]), tags=("even" if i % 2 == 0 else "odd",))

        def open_dialog(existing: dict[str, Any] | None = None) -> None:
            fields = [
                {"key": "name", "label": "Full Name", "required": True},
                {"key": "phone", "label": "Phone"},
                {"key": "email", "label": "Email", "required": True},
                {"key": "address", "label": "Address", "type": "textarea"},
            ]

            def submit(data: dict[str, Any]) -> None:
                if existing:
                    self.backend.update_client(existing["id"], data["name"], data["phone"], data["email"], data["address"])
                else:
                    self.backend.create_client(data["name"], data["phone"], data["email"], data["address"])

            dlg = CyberFormDialog(self.root, "Edit Client" if existing else "Add Client", fields, submit, existing)
            if dlg.saved:
                load_rows()
                self._status_var.set("> Client saved")

        def delete_selected() -> None:
            cid = self._selected_id(tree)
            if not cid:
                return
            if not messagebox.askyesno("Confirm", "Delete selected client?"):
                return
            try:
                self.backend.delete_client(cid)
                load_rows()
                self._status_var.set("> Client deleted")
            except Exception as exc:
                messagebox.showerror("Cannot Delete Client", str(exc))

        make_cyber_button(toolbar, "SEARCH", load_rows, accent="outline", pady=4).pack(side="left", padx=4)
        make_cyber_button(toolbar, "DELETE", delete_selected, accent="danger", pady=4).pack(side="right", padx=4)
        make_cyber_button(toolbar, "EDIT", lambda: open_dialog(cache[self._selected_id(tree)]) if self._selected_id(tree) in cache else messagebox.showinfo("Select", "Select a client first."), accent="outline", pady=4).pack(side="right", padx=4)
        make_cyber_button(toolbar, "+ ADD CLIENT", lambda: open_dialog(None), accent="magenta", pady=4).pack(side="right", padx=4)
        ent.bind("<Return>", lambda _e: load_rows())
        load_rows()

    # ================= ADMIN PACKAGES (FR-3.1, 3.2, 3.4) =================
    def _build_admin_packages(self) -> None:
        assert self.content is not None
        toolbar = tk.Frame(self.content, bg=PALETTE["bg_panel"], padx=12, pady=10, highlightthickness=1, highlightbackground=PALETTE["cyan_dim"])
        toolbar.pack(fill="x", pady=(0, 12))
        tk.Label(toolbar, text="PACKAGE MANAGEMENT", bg=PALETTE["bg_panel"], fg=PALETTE["cyan"], font=FONTS["heading"]).pack(side="left", padx=(0, 12))

        q_var = tk.StringVar()
        ent = tk.Entry(toolbar, textvariable=q_var, width=26)
        style_entry(ent)
        ent.pack(side="left", padx=4, ipady=4)

        tree = self._create_tree(
            self.content,
            [
                ("id", "ID", 50),
                ("name", "PACKAGE NAME", 210),
                ("price", "PRICE ($)", 100),
                ("duration", "DURATION (HRS)", 120),
                ("desc", "DESCRIPTION", 420),
            ],
        )
        cache: dict[int, dict[str, Any]] = {}

        def load_rows() -> None:
            rows = self.backend.list_packages(q_var.get())
            tree.delete(*tree.get_children())
            cache.clear()
            for i, p in enumerate(rows):
                cache[p["id"]] = p
                tree.insert("", "end", iid=str(p["id"]), values=(p["id"], p["name"], f"${p['price']:,.2f}", p["duration_hours"], p["description"]), tags=("even" if i % 2 == 0 else "odd",))

        def open_dialog(existing: dict[str, Any] | None = None) -> None:
            fields = [
                {"key": "name", "label": "Package Name", "required": True},
                {"key": "price", "label": "Price ($ >= 0)", "cast": "float", "required": True, "default": 0.0},
                {"key": "duration_hours", "label": "Duration (Hours > 0)", "cast": "float", "required": True, "default": 2.0},
                {"key": "description", "label": "Description", "type": "textarea"},
            ]

            def submit(data: dict[str, Any]) -> None:
                if existing:
                    self.backend.update_package(existing["id"], data["name"], data["description"], data["price"], data["duration_hours"])
                else:
                    self.backend.create_package(data["name"], data["description"], data["price"], data["duration_hours"])

            dlg = CyberFormDialog(self.root, "Edit Package" if existing else "Add Package", fields, submit, existing)
            if dlg.saved:
                load_rows()
                self._status_var.set("> Package saved")

        def delete_selected() -> None:
            pid = self._selected_id(tree)
            if not pid:
                return
            if not messagebox.askyesno("Confirm", "Delete selected package?"):
                return
            try:
                self.backend.delete_package(pid)
                load_rows()
                self._status_var.set("> Package deleted")
            except Exception as exc:
                messagebox.showerror("Cannot Delete Package", str(exc))

        make_cyber_button(toolbar, "SEARCH", load_rows, accent="outline", pady=4).pack(side="left", padx=4)
        make_cyber_button(toolbar, "DELETE", delete_selected, accent="danger", pady=4).pack(side="right", padx=4)
        make_cyber_button(toolbar, "EDIT", lambda: open_dialog(cache[self._selected_id(tree)]) if self._selected_id(tree) in cache else messagebox.showinfo("Select", "Select a package first."), accent="outline", pady=4).pack(side="right", padx=4)
        make_cyber_button(toolbar, "+ ADD PACKAGE", lambda: open_dialog(None), accent="magenta", pady=4).pack(side="right", padx=4)
        ent.bind("<Return>", lambda _e: load_rows())
        load_rows()

    # ================= ADMIN PHOTOGRAPHERS (FR-1.6, 3.3, 3.4) =================
    def _build_admin_photographers(self) -> None:
        assert self.content is not None
        toolbar = tk.Frame(self.content, bg=PALETTE["bg_panel"], padx=12, pady=10, highlightthickness=1, highlightbackground=PALETTE["cyan_dim"])
        toolbar.pack(fill="x", pady=(0, 12))
        tk.Label(toolbar, text="PHOTOGRAPHER MANAGEMENT", bg=PALETTE["bg_panel"], fg=PALETTE["cyan"], font=FONTS["heading"]).pack(side="left", padx=(0, 12))

        q_var = tk.StringVar()
        ent = tk.Entry(toolbar, textvariable=q_var, width=26)
        style_entry(ent)
        ent.pack(side="left", padx=4, ipady=4)

        tree = self._create_tree(
            self.content,
            [
                ("id", "ID", 50),
                ("name", "NAME", 190),
                ("phone", "PHONE", 150),
                ("specialty", "SPECIALTY", 240),
                ("username", "LOGIN USERNAME", 150),
                ("bookings", "BOOKINGS", 90),
            ],
        )
        cache: dict[int, dict[str, Any]] = {}

        def load_rows() -> None:
            rows = self.backend.list_photographers(q_var.get())
            tree.delete(*tree.get_children())
            cache.clear()
            for i, ph in enumerate(rows):
                cache[ph["id"]] = ph
                tree.insert("", "end", iid=str(ph["id"]), values=(ph["id"], ph["name"], ph["phone"], ph["specialty"], ph["username"], ph["booking_count"]), tags=("even" if i % 2 == 0 else "odd",))

        def open_dialog(existing: dict[str, Any] | None = None) -> None:
            fields = [
                {"key": "name", "label": "Full Name", "required": True},
                {"key": "phone", "label": "Phone"},
                {"key": "specialty", "label": "Specialty", "required": True},
            ]
            if not existing:
                fields.extend([
                    {"key": "username", "label": "Login Username (auto if blank)"},
                    {"key": "password", "label": "Initial Password (default: photo123)", "default": "photo123"},
                ])

            created_info: dict[str, Any] = {}

            def submit(data: dict[str, Any]) -> None:
                if existing:
                    self.backend.update_photographer(existing["id"], data["name"], data["phone"], data["specialty"])
                else:
                    res = self.backend.create_photographer(
                        name=data["name"],
                        phone=data["phone"],
                        specialty=data["specialty"],
                        username=data.get("username", ""),
                        password=data.get("password", "photo123"),
                    )
                    created_info.update(res)

            dlg = CyberFormDialog(self.root, "Edit Photographer" if existing else "Add Photographer", fields, submit, existing)
            if dlg.saved:
                load_rows()
                if created_info:
                    messagebox.showinfo(
                        "Photographer Login Created",
                        f"Photographer '{created_info['name']}' added.\n\n"
                        f"Auto-created Login Account:\n"
                        f"Role: Photographer\n"
                        f"Username: {created_info['username']}\n"
                        f"Password: {created_info['initial_password']}",
                    )
                self._status_var.set("> Photographer saved")

        def delete_selected() -> None:
            pid = self._selected_id(tree)
            if not pid:
                return
            if not messagebox.askyesno("Confirm", "Delete selected photographer?"):
                return
            try:
                self.backend.delete_photographer(pid)
                load_rows()
                self._status_var.set("> Photographer deleted")
            except Exception as exc:
                messagebox.showerror("Cannot Delete Photographer", str(exc))

        make_cyber_button(toolbar, "SEARCH", load_rows, accent="outline", pady=4).pack(side="left", padx=4)
        make_cyber_button(toolbar, "DELETE", delete_selected, accent="danger", pady=4).pack(side="right", padx=4)
        make_cyber_button(toolbar, "EDIT", lambda: open_dialog(cache[self._selected_id(tree)]) if self._selected_id(tree) in cache else messagebox.showinfo("Select", "Select a photographer first."), accent="outline", pady=4).pack(side="right", padx=4)
        make_cyber_button(toolbar, "+ ADD PHOTOGRAPHER", lambda: open_dialog(None), accent="magenta", pady=4).pack(side="right", padx=4)
        ent.bind("<Return>", lambda _e: load_rows())
        load_rows()

    # ================= CLIENT PORTAL (FR-5.x, FR-7.4) =================
    def _build_client_home(self) -> None:
        assert self.content is not None and self.session is not None
        summary = self.backend.get_role_summary("Client", self.session["linked_id"])

        kpi_row = tk.Frame(self.content, bg=PALETTE["bg_void"])
        kpi_row.pack(fill="x", pady=(0, 14))
        for idx in range(4):
            kpi_row.grid_columnconfigure(idx, weight=1, uniform="ckpi")

        for idx, (title, val, sub, color) in enumerate([
            ("My Total Bookings", str(summary["total"]), "All requests", PALETTE["cyan"]),
            ("Pending Requests", str(summary["pending"]), "Awaiting confirmation", PALETTE["yellow"]),
            ("Confirmed Shoots", str(summary["confirmed"]), "Scheduled sessions", PALETTE["magenta"]),
            ("Completed Shoots", str(summary["completed"]), "Finished sessions", PALETTE["green"]),
        ]):
            card = CyberKpiCard(kpi_row, title, color)
            card.set_data(val, sub)
            card.grid(row=0, column=idx, sticky="nsew", padx=(0 if idx == 0 else 10, 0))

        panel = tk.Frame(self.content, bg=PALETTE["bg_panel"], padx=14, pady=12, highlightthickness=1, highlightbackground=PALETTE["cyan_dim"])
        panel.pack(fill="both", expand=True)

        hdr = tk.Frame(panel, bg=PALETTE["bg_panel"])
        hdr.pack(fill="x", pady=(0, 10))
        tk.Label(hdr, text="STUDIO PACKAGE CATALOGUE", bg=PALETTE["bg_panel"], fg=PALETTE["cyan"], font=FONTS["heading"]).pack(side="left")
        make_cyber_button(hdr, "BOOK A SESSION", lambda: self.show_page("client_book"), accent="magenta", pady=4).pack(side="right")

        tree = self._create_tree(
            panel,
            [
                ("name", "PACKAGE", 220),
                ("price", "PRICE", 100),
                ("duration", "DURATION (HRS)", 125),
                ("desc", "DESCRIPTION", 460),
            ],
        )
        for i, p in enumerate(self.backend.list_packages()):
            tree.insert("", "end", iid=str(p["id"]), values=(p["name"], f"${p['price']:,.2f}", p["duration_hours"], p["description"]), tags=("even" if i % 2 == 0 else "odd",))
        self._status_var.set("> Client Home loaded")

    def _build_client_book(self) -> None:
        assert self.content is not None and self.session is not None
        packages = self.backend.list_packages()
        photogs = self.backend.list_photographers()

        panel = tk.Frame(self.content, bg=PALETTE["bg_panel"], padx=24, pady=20, highlightthickness=1, highlightbackground=PALETTE["magenta_dim"])
        panel.pack(fill="both", expand=True)
        tk.Label(panel, text="BOOK A PHOTOGRAPHY SESSION", bg=PALETTE["bg_panel"], fg=PALETTE["cyan"], font=FONTS["heading"]).pack(anchor="w", pady=(0, 14))

        if not packages or not photogs:
            tk.Label(panel, text="No packages or photographers are currently configured.", bg=PALETTE["bg_panel"], fg=PALETTE["red"], font=FONTS["body"]).pack(anchor="w")
            return

        pkg_map = {f"{p['name']} — ${p['price']:,.2f} ({p['duration_hours']} hrs)": p["id"] for p in packages}
        ph_map = {f"{ph['name']} ({ph['specialty']})": ph["id"] for ph in photogs}

        pkg_var = tk.StringVar(value=next(iter(pkg_map)))
        ph_var = tk.StringVar(value=next(iter(ph_map)))
        date_var = tk.StringVar(value=date.today().isoformat())
        time_var = tk.StringVar(value="16:00")
        loc_var = tk.StringVar()
        err_var = tk.StringVar()

        grid = tk.Frame(panel, bg=PALETTE["bg_panel"])
        grid.pack(fill="x", pady=6)

        rows = [
            ("PACKAGE", ttk.Combobox(grid, textvariable=pkg_var, values=list(pkg_map.keys()), state="readonly", width=48)),
            ("PHOTOGRAPHER", ttk.Combobox(grid, textvariable=ph_var, values=list(ph_map.keys()), state="readonly", width=48)),
            ("DATE (YYYY-MM-DD)", tk.Entry(grid, textvariable=date_var, width=51)),
            ("TIME (HH:MM)", tk.Entry(grid, textvariable=time_var, width=51)),
            ("LOCATION", tk.Entry(grid, textvariable=loc_var, width=51)),
        ]
        for idx, (lbl, widget) in enumerate(rows):
            tk.Label(grid, text=lbl, bg=PALETTE["bg_panel"], fg=PALETTE["text_dim"], font=FONTS["mono"]).grid(row=idx, column=0, sticky="w", pady=8, padx=(0, 16))
            if isinstance(widget, ttk.Combobox):
                widget.grid(row=idx, column=1, sticky="w", pady=8)
            else:
                style_entry(widget)
                widget.grid(row=idx, column=1, sticky="w", pady=8, ipady=5)

        tk.Label(panel, textvariable=err_var, bg=PALETTE["bg_panel"], fg=PALETTE["red"], font=FONTS["mono"], wraplength=600, justify="left").pack(anchor="w", pady=(8, 4))

        def submit_request() -> None:
            err_var.set("")
            try:
                created = self.backend.request_client_booking(
                    client_id=self.session["linked_id"],
                    package_id=pkg_map[pkg_var.get()],
                    photographer_id=ph_map[ph_var.get()],
                    shoot_date=date_var.get(),
                    start_time=time_var.get(),
                    location=loc_var.get(),
                )
                self._status_var.set(f"> Session requested (#{created['id']}, Pending)")
                messagebox.showinfo("Request Submitted", f"Booking #{created['id']} created with status Pending.")
                self.show_page("client_bookings")
            except Exception as exc:
                err_var.set(f"Error: {exc}")

        make_cyber_button(panel, "SUBMIT BOOKING REQUEST", submit_request, accent="magenta", pady=8).pack(anchor="w", pady=(10, 0))

    def _build_client_bookings(self) -> None:
        assert self.content is not None and self.session is not None
        toolbar = tk.Frame(self.content, bg=PALETTE["bg_panel"], padx=12, pady=10, highlightthickness=1, highlightbackground=PALETTE["cyan_dim"])
        toolbar.pack(fill="x", pady=(0, 12))
        tk.Label(toolbar, text="MY BOOKINGS", bg=PALETTE["bg_panel"], fg=PALETTE["cyan"], font=FONTS["heading"]).pack(side="left")

        tree = self._create_tree(
            self.content,
            [
                ("id", "ID", 50),
                ("package", "PACKAGE", 180),
                ("photographer", "PHOTOGRAPHER", 150),
                ("date", "DATE", 100),
                ("time", "TIME", 70),
                ("location", "LOCATION", 180),
                ("total", "TOTAL", 90),
                ("paid", "PAID", 90),
                ("bal", "BALANCE", 90),
                ("status", "STATUS", 100),
            ],
        )

        def load_rows() -> None:
            rows = self.backend.list_bookings(client_id=self.session["linked_id"])
            tree.delete(*tree.get_children())
            for i, b in enumerate(rows):
                tree.insert(
                    "",
                    "end",
                    iid=str(b["id"]),
                    values=(b["id"], b["package_name"], b["photographer_name"], b["shoot_date"], b["start_time"], b["location"], f"${b['total_amount']:,.2f}", f"${b['paid_amount']:,.2f}", f"${b['balance']:,.2f}", b["status"]),
                    tags=("even" if i % 2 == 0 else "odd",),
                )

        def cancel_selected() -> None:
            bid = self._selected_id(tree)
            if not bid:
                messagebox.showinfo("Select", "Select one of your bookings first.")
                return
            try:
                self.backend.cancel_client_booking(self.session["linked_id"], bid)
                load_rows()
                self._status_var.set(f"> Cancelled booking #{bid}")
            except Exception as exc:
                messagebox.showerror("Cannot Cancel", str(exc))

        make_cyber_button(toolbar, "CANCEL BOOKING", cancel_selected, accent="danger", pady=4).pack(side="right", padx=4)
        make_cyber_button(toolbar, "+ BOOK SESSION", lambda: self.show_page("client_book"), accent="magenta", pady=4).pack(side="right", padx=4)
        load_rows()

    # ================= PHOTOGRAPHER PORTAL (FR-6.x, FR-7.4) =================
    def _build_photographer_home(self) -> None:
        assert self.content is not None and self.session is not None
        summary = self.backend.get_role_summary("Photographer", self.session["linked_id"])

        kpi_row = tk.Frame(self.content, bg=PALETTE["bg_void"])
        kpi_row.pack(fill="x", pady=(0, 14))
        for idx in range(4):
            kpi_row.grid_columnconfigure(idx, weight=1, uniform="pkpi")

        for idx, (title, val, sub, color) in enumerate([
            ("Assigned Sessions", str(summary["total"]), "Total assignments", PALETTE["cyan"]),
            ("Pending Requests", str(summary["pending"]), "Needs Accept / Decline", PALETTE["yellow"]),
            ("Confirmed Shoots", str(summary["confirmed"]), "Ready to shoot", PALETTE["magenta"]),
            ("Completed Shoots", str(summary["completed"]), "Marked done", PALETTE["green"]),
        ]):
            card = CyberKpiCard(kpi_row, title, color)
            card.set_data(val, sub)
            card.grid(row=0, column=idx, sticky="nsew", padx=(0 if idx == 0 else 10, 0))

        panel = tk.Frame(self.content, bg=PALETTE["bg_panel"], padx=18, pady=18, highlightthickness=1, highlightbackground=PALETTE["cyan_dim"])
        panel.pack(fill="both", expand=True)
        tk.Label(panel, text="PHOTOGRAPHER OPERATIONS BRIEFING", bg=PALETTE["bg_panel"], fg=PALETTE["cyan"], font=FONTS["heading"]).pack(anchor="w", pady=(0, 8))
        tk.Label(
            panel,
            text="Review incoming Pending session requests and accept or decline them in My Schedule.\nMark Confirmed shoots as Completed once the session concludes.",
            bg=PALETTE["bg_panel"],
            fg=PALETTE["text"],
            font=FONTS["body"],
            justify="left",
        ).pack(anchor="w", pady=(0, 14))
        make_cyber_button(panel, "OPEN MY SCHEDULE", lambda: self.show_page("photo_schedule"), accent="magenta", pady=8).pack(anchor="w")

    def _build_photographer_schedule(self) -> None:
        assert self.content is not None and self.session is not None
        toolbar = tk.Frame(self.content, bg=PALETTE["bg_panel"], padx=12, pady=10, highlightthickness=1, highlightbackground=PALETTE["cyan_dim"])
        toolbar.pack(fill="x", pady=(0, 12))
        tk.Label(toolbar, text="MY ASSIGNED SCHEDULE", bg=PALETTE["bg_panel"], fg=PALETTE["cyan"], font=FONTS["heading"]).pack(side="left")

        tree = self._create_tree(
            self.content,
            [
                ("id", "ID", 50),
                ("date", "DATE", 100),
                ("time", "TIME", 70),
                ("client", "CLIENT NAME", 150),
                ("phone", "CLIENT PHONE", 140),
                ("package", "PACKAGE", 180),
                ("location", "LOCATION", 180),
                ("status", "STATUS", 100),
            ],
        )

        def load_rows() -> None:
            rows = self.backend.list_bookings(photographer_id=self.session["linked_id"])
            tree.delete(*tree.get_children())
            for i, b in enumerate(rows):
                tree.insert(
                    "",
                    "end",
                    iid=str(b["id"]),
                    values=(b["id"], b["shoot_date"], b["start_time"], b["client_name"], b["client_phone"], b["package_name"], b["location"], b["status"]),
                    tags=("even" if i % 2 == 0 else "odd",),
                )

        def do_action(action: str) -> None:
            bid = self._selected_id(tree)
            if not bid:
                messagebox.showinfo("Select", "Select an assigned session first.")
                return
            try:
                updated = self.backend.photographer_respond_booking(self.session["linked_id"], bid, action)
                load_rows()
                self._status_var.set(f"> Booking #{bid} updated to {updated['status']}")
            except Exception as exc:
                messagebox.showerror("Action Rejected", str(exc))

        make_cyber_button(toolbar, "MARK DONE", lambda: do_action("complete"), accent="cyan", pady=4).pack(side="right", padx=4)
        make_cyber_button(toolbar, "DECLINE", lambda: do_action("decline"), accent="danger", pady=4).pack(side="right", padx=4)
        make_cyber_button(toolbar, "ACCEPT", lambda: do_action("accept"), accent="magenta", pady=4).pack(side="right", padx=4)
        load_rows()
