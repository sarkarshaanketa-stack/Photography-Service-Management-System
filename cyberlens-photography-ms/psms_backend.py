"""Pure Python standard-library SQLite backend and business logic for PSMS."""

from __future__ import annotations

import csv
import hashlib
import os
import re
import sqlite3
import sys
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Iterator

ROLES = ("Admin", "Client", "Photographer")
BOOKING_STATUSES = ("Pending", "Confirmed", "Completed", "Cancelled")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TIME_RE = re.compile(r"^\d{2}:\d{2}$")


def get_default_db_path() -> Path:
    """Return a persistent writable SQLite path for both source and frozen .exe runs."""
    env_path = os.environ.get("PSMS_DB_PATH")
    if env_path:
        path = Path(env_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

    if getattr(sys, "frozen", False):
        base = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "CyberLensPSMS"
    else:
        base = Path(__file__).resolve().parent / "data"
    base.mkdir(parents=True, exist_ok=True)
    return base / "psms.db"


def hash_password(password: str) -> str:
    """Hash a password using SHA-256 (per SRS Section 3.3.8)."""
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def parse_iso_date(value: str) -> date:
    raw = str(value or "").strip()
    if not DATE_RE.match(raw):
        raise ValueError("Date must use ISO 8601 format YYYY-MM-DD.")
    try:
        return datetime.strptime(raw, "%Y-%m-%d").date()
    except ValueError as exc:
        raise ValueError("Invalid calendar date.") from exc


def parse_iso_time_minutes(value: str) -> int:
    raw = str(value or "").strip()
    if not TIME_RE.match(raw):
        raise ValueError("Time must use 24-hour ISO 8601 format HH:MM.")
    parts = raw.split(":")
    hour, minute = int(parts[0]), int(parts[1])
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ValueError("Time must be between 00:00 and 23:59.")
    return hour * 60 + minute


def format_minutes(minutes: int) -> str:
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('Admin', 'Client', 'Photographer')),
    linked_id INTEGER,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS clients (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    phone TEXT NOT NULL DEFAULT '',
    email TEXT NOT NULL DEFAULT '',
    address TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS packages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    price REAL NOT NULL CHECK(price >= 0),
    duration_hours REAL NOT NULL CHECK(duration_hours > 0),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS photographers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    phone TEXT NOT NULL DEFAULT '',
    specialty TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    client_id INTEGER NOT NULL,
    package_id INTEGER NOT NULL,
    photographer_id INTEGER NOT NULL,
    shoot_date TEXT NOT NULL,
    start_time TEXT NOT NULL,
    location TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Pending' CHECK(status IN ('Pending', 'Confirmed', 'Completed', 'Cancelled')),
    total_amount REAL NOT NULL CHECK(total_amount >= 0),
    paid_amount REAL NOT NULL DEFAULT 0 CHECK(paid_amount >= 0),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (client_id) REFERENCES clients(id) ON DELETE RESTRICT,
    FOREIGN KEY (package_id) REFERENCES packages(id) ON DELETE RESTRICT,
    FOREIGN KEY (photographer_id) REFERENCES photographers(id) ON DELETE RESTRICT
);
"""


class PSMSBackend:
    """Layered business-logic and SQLite persistence service for PSMS."""

    def __init__(self, db_path: Path | str | None = None) -> None:
        self.db_path = Path(db_path) if db_path else get_default_db_path()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_db()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path, timeout=15.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_db(self) -> None:
        with self.connect() as conn:
            conn.executescript(SCHEMA_SQL)
            user_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            if user_count == 0:
                self._seed_demo_data(conn)

    def _seed_demo_data(self, conn: sqlite3.Connection) -> None:
        today = date.today()
        d1 = (today + timedelta(days=1)).isoformat()
        d2 = (today + timedelta(days=3)).isoformat()
        d3 = (today + timedelta(days=5)).isoformat()
        d_past = (today - timedelta(days=4)).isoformat()

        clients = [
            ("Aria Vance", "+91-98300-11223", "aria.vance@neokorp.io", "Sector V, Salt Lake, Kolkata"),
            ("Rohan Sen", "+91-98300-44556", "rohan.sen@chromamail.com", "Park Street, Kolkata"),
            ("Meera Roy", "+91-98300-77889", "meera.roy@synthwave.in", "New Town Action Area II"),
        ]
        conn.executemany(
            "INSERT INTO clients (name, phone, email, address) VALUES (?, ?, ?, ?)",
            clients,
        )

        packages = [
            ("Neon Portrait Session", "2-hour cyberpunk studio or street portrait session with RGB lighting.", 350.0, 2.0),
            ("Cyber Wedding Full-Day", "Full-day 8-hour wedding coverage across ceremony and reception.", 2200.0, 8.0),
            ("Editorial Fashion Shoot", "4-hour magazine & lookbook session with two lighting setups.", 950.0, 4.0),
            ("Corporate Event Coverage", "3-hour keynote, branding, and candid event photography.", 700.0, 3.0),
        ]
        conn.executemany(
            "INSERT INTO packages (name, description, price, duration_hours) VALUES (?, ?, ?, ?)",
            packages,
        )

        photographers = [
            ("Jax Reyes", "+91-99000-10001", "Neon Portrait & Fashion"),
            ("Nyx Calder", "+91-99000-10002", "Weddings & Events"),
            ("Zane Kurosawa", "+91-99000-10003", "Commercial & Editorial"),
        ]
        conn.executemany(
            "INSERT INTO photographers (name, phone, specialty) VALUES (?, ?, ?)",
            photographers,
        )

        users = [
            ("admin", hash_password("admin123"), "Admin", None),
            ("client1", hash_password("client123"), "Client", 1),
            ("client2", hash_password("client123"), "Client", 2),
            ("photo1", hash_password("photo123"), "Photographer", 1),
            ("photo2", hash_password("photo123"), "Photographer", 2),
            ("photo3", hash_password("photo123"), "Photographer", 3),
        ]
        conn.executemany(
            "INSERT INTO users (username, password_hash, role, linked_id) VALUES (?, ?, ?, ?)",
            users,
        )

        bookings = [
            (1, 3, 1, d1, "17:00", "CyberLens Studio Bay A", "Confirmed", 950.0, 450.0),
            (2, 1, 1, d2, "19:00", "Neon Rooftop, Sector V", "Pending", 350.0, 0.0),
            (3, 2, 2, d3, "10:00", "Glass Pavilion Banquet", "Confirmed", 2200.0, 1100.0),
            (1, 4, 3, d_past, "14:00", "Tech Park Auditorium", "Completed", 700.0, 700.0),
        ]
        conn.executemany(
            """
            INSERT INTO bookings (
                client_id, package_id, photographer_id,
                shoot_date, start_time, location, status, total_amount, paid_amount
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            bookings,
        )

    # ---------------- Authentication & Registration (FR-1.x) ----------------
    def authenticate(self, role: str, username: str, password: str) -> dict[str, Any]:
        role = str(role or "").strip()
        username = str(username or "").strip()
        password = str(password or "")
        if role not in ROLES:
            raise ValueError("Please select a valid role.")
        if not username or not password:
            raise ValueError("Username and password are required.")

        pw_hash = hash_password(password)
        with self.connect() as conn:
            row = conn.execute(
                "SELECT id, username, role, linked_id FROM users WHERE username = ? AND role = ? AND password_hash = ?",
                (username, role, pw_hash),
            ).fetchone()
            if not row:
                raise ValueError("Invalid login credentials for the selected role.")

            session = dict(row)
            session["display_name"] = username
            if role == "Client" and session["linked_id"]:
                c = conn.execute("SELECT name FROM clients WHERE id = ?", (session["linked_id"],)).fetchone()
                if c:
                    session["display_name"] = c["name"]
            elif role == "Photographer" and session["linked_id"]:
                p = conn.execute("SELECT name FROM photographers WHERE id = ?", (session["linked_id"],)).fetchone()
                if p:
                    session["display_name"] = p["name"]
            elif role == "Admin":
                session["display_name"] = "Studio Admin"
            return session

    def register_client(
        self,
        full_name: str,
        email: str,
        username: str,
        password: str,
        phone: str = "",
        address: str = "",
    ) -> dict[str, Any]:
        full_name = str(full_name or "").strip()
        email = str(email or "").strip()
        username = str(username or "").strip()
        password = str(password or "")
        phone = str(phone or "").strip()
        address = str(address or "").strip()

        if not full_name:
            raise ValueError("Full name is required.")
        if not email or not EMAIL_RE.match(email):
            raise ValueError("Please enter a valid email address.")
        if len(username) < 3:
            raise ValueError("Username must be at least 3 characters long.")
        if len(password) < 4:
            raise ValueError("Password must be at least 4 characters long.")

        with self.connect() as conn:
            dup = conn.execute("SELECT 1 FROM users WHERE username = ?", (username,)).fetchone()
            if dup:
                raise ValueError("Username is already taken. Choose another one.")

            cur = conn.execute(
                "INSERT INTO clients (name, phone, email, address) VALUES (?, ?, ?, ?)",
                (full_name, phone, email, address),
            )
            client_id = cur.lastrowid
            user_cur = conn.execute(
                "INSERT INTO users (username, password_hash, role, linked_id) VALUES (?, ?, 'Client', ?)",
                (username, hash_password(password), client_id),
            )
            return {
                "id": user_cur.lastrowid,
                "username": username,
                "role": "Client",
                "linked_id": client_id,
                "display_name": full_name,
            }

    # ---------------- Client Management (FR-2.x) ----------------
    def list_clients(self, query: str = "") -> list[dict[str, Any]]:
        q = query.strip()
        like = f"%{q}%"
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT c.*, COUNT(b.id) AS booking_count
                FROM clients c
                LEFT JOIN bookings b ON b.client_id = c.id
                WHERE (? = '' OR c.name LIKE ? OR c.email LIKE ? OR c.phone LIKE ? OR c.address LIKE ?)
                GROUP BY c.id
                ORDER BY c.id DESC
                """,
                (q, like, like, like, like),
            ).fetchall()
            return [dict(r) for r in rows]

    def create_client(self, name: str, phone: str, email: str, address: str) -> dict[str, Any]:
        name = str(name or "").strip()
        phone = str(phone or "").strip()
        email = str(email or "").strip()
        address = str(address or "").strip()
        if not name:
            raise ValueError("Client name is required.")
        if email and not EMAIL_RE.match(email):
            raise ValueError("Invalid email format.")
        if not email:
            raise ValueError("Client email is required.")

        with self.connect() as conn:
            cur = conn.execute(
                "INSERT INTO clients (name, phone, email, address) VALUES (?, ?, ?, ?)",
                (name, phone, email, address),
            )
            return dict(conn.execute("SELECT * FROM clients WHERE id = ?", (cur.lastrowid,)).fetchone())

    def update_client(self, client_id: int, name: str, phone: str, email: str, address: str) -> dict[str, Any]:
        name = str(name or "").strip()
        phone = str(phone or "").strip()
        email = str(email or "").strip()
        address = str(address or "").strip()
        if not name:
            raise ValueError("Client name is required.")
        if not email or not EMAIL_RE.match(email):
            raise ValueError("Invalid email format.")

        with self.connect() as conn:
            cur = conn.execute(
                "UPDATE clients SET name=?, phone=?, email=?, address=? WHERE id=?",
                (name, phone, email, address, client_id),
            )
            if cur.rowcount == 0:
                raise KeyError("Client not found.")
            return dict(conn.execute("SELECT * FROM clients WHERE id = ?", (client_id,)).fetchone())

    def delete_client(self, client_id: int) -> None:
        with self.connect() as conn:
            in_use = conn.execute("SELECT COUNT(*) FROM bookings WHERE client_id = ?", (client_id,)).fetchone()[0]
            if in_use > 0:
                raise ValueError("Cannot delete client: client is referenced by existing bookings.")
            conn.execute("DELETE FROM users WHERE role = 'Client' AND linked_id = ?", (client_id,))
            cur = conn.execute("DELETE FROM clients WHERE id = ?", (client_id,))
            if cur.rowcount == 0:
                raise KeyError("Client not found.")

    # ---------------- Package Management (FR-3.1, FR-3.2, FR-3.4) ----------------
    def list_packages(self, query: str = "") -> list[dict[str, Any]]:
        q = query.strip()
        like = f"%{q}%"
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM packages
                WHERE (? = '' OR name LIKE ? OR description LIKE ?)
                ORDER BY price ASC, id ASC
                """,
                (q, like, like),
            ).fetchall()
            return [dict(r) for r in rows]

    def create_package(self, name: str, description: str, price: float, duration_hours: float) -> dict[str, Any]:
        name = str(name or "").strip()
        description = str(description or "").strip()
        if not name:
            raise ValueError("Package name is required.")
        price_val = float(price)
        dur_val = float(duration_hours)
        if price_val < 0:
            raise ValueError("Package price must be 0 or greater.")
        if dur_val <= 0:
            raise ValueError("Package duration must be greater than 0 hours.")

        with self.connect() as conn:
            cur = conn.execute(
                "INSERT INTO packages (name, description, price, duration_hours) VALUES (?, ?, ?, ?)",
                (name, description, round(price_val, 2), dur_val),
            )
            return dict(conn.execute("SELECT * FROM packages WHERE id = ?", (cur.lastrowid,)).fetchone())

    def update_package(
        self, package_id: int, name: str, description: str, price: float, duration_hours: float
    ) -> dict[str, Any]:
        name = str(name or "").strip()
        description = str(description or "").strip()
        if not name:
            raise ValueError("Package name is required.")
        price_val = float(price)
        dur_val = float(duration_hours)
        if price_val < 0:
            raise ValueError("Package price must be 0 or greater.")
        if dur_val <= 0:
            raise ValueError("Package duration must be greater than 0 hours.")

        with self.connect() as conn:
            cur = conn.execute(
                "UPDATE packages SET name=?, description=?, price=?, duration_hours=? WHERE id=?",
                (name, description, round(price_val, 2), dur_val, package_id),
            )
            if cur.rowcount == 0:
                raise KeyError("Package not found.")
            return dict(conn.execute("SELECT * FROM packages WHERE id = ?", (package_id,)).fetchone())

    def delete_package(self, package_id: int) -> None:
        with self.connect() as conn:
            in_use = conn.execute("SELECT COUNT(*) FROM bookings WHERE package_id = ?", (package_id,)).fetchone()[0]
            if in_use > 0:
                raise ValueError("Cannot delete package: package is used by existing bookings.")
            cur = conn.execute("DELETE FROM packages WHERE id = ?", (package_id,))
            if cur.rowcount == 0:
                raise KeyError("Package not found.")

    # ---------------- Photographer Management (FR-1.6, FR-3.3, FR-3.4) ----------------
    def list_photographers(self, query: str = "") -> list[dict[str, Any]]:
        q = query.strip()
        like = f"%{q}%"
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT ph.*, COALESCE(u.username, '') AS username, COUNT(b.id) AS booking_count
                FROM photographers ph
                LEFT JOIN users u ON u.role = 'Photographer' AND u.linked_id = ph.id
                LEFT JOIN bookings b ON b.photographer_id = ph.id
                WHERE (? = '' OR ph.name LIKE ? OR ph.specialty LIKE ? OR ph.phone LIKE ? OR COALESCE(u.username, '') LIKE ?)
                GROUP BY ph.id
                ORDER BY ph.id ASC
                """,
                (q, like, like, like, like),
            ).fetchall()
            return [dict(r) for r in rows]

    def _generate_unique_photographer_username(self, conn: sqlite3.Connection, name: str) -> str:
        slug = re.sub(r"[^a-z0-9]+", "", name.lower())[:10] or "photo"
        candidate = slug
        suffix = 1
        while conn.execute("SELECT 1 FROM users WHERE username = ?", (candidate,)).fetchone():
            suffix += 1
            candidate = f"{slug}{suffix}"
        if len(candidate) < 3:
            candidate = f"photo{suffix}"
        return candidate

    def create_photographer(
        self,
        name: str,
        phone: str,
        specialty: str,
        username: str = "",
        password: str = "",
    ) -> dict[str, Any]:
        name = str(name or "").strip()
        phone = str(phone or "").strip()
        specialty = str(specialty or "").strip()
        username = str(username or "").strip()
        password = str(password or "").strip() or "photo123"

        if not name:
            raise ValueError("Photographer name is required.")
        if username and len(username) < 3:
            raise ValueError("Photographer username must be at least 3 characters.")
        if len(password) < 4:
            raise ValueError("Photographer password must be at least 4 characters.")

        with self.connect() as conn:
            if username:
                if conn.execute("SELECT 1 FROM users WHERE username = ?", (username,)).fetchone():
                    raise ValueError(f"Username '{username}' already exists.")
            else:
                username = self._generate_unique_photographer_username(conn, name)

            cur = conn.execute(
                "INSERT INTO photographers (name, phone, specialty) VALUES (?, ?, ?)",
                (name, phone, specialty),
            )
            photog_id = cur.lastrowid
            # FR-1.6: automatically create photographer login account
            conn.execute(
                "INSERT INTO users (username, password_hash, role, linked_id) VALUES (?, ?, 'Photographer', ?)",
                (username, hash_password(password), photog_id),
            )
            record = dict(conn.execute("SELECT * FROM photographers WHERE id = ?", (photog_id,)).fetchone())
            record["username"] = username
            record["initial_password"] = password
            return record

    def update_photographer(self, photog_id: int, name: str, phone: str, specialty: str) -> dict[str, Any]:
        name = str(name or "").strip()
        phone = str(phone or "").strip()
        specialty = str(specialty or "").strip()
        if not name:
            raise ValueError("Photographer name is required.")

        with self.connect() as conn:
            cur = conn.execute(
                "UPDATE photographers SET name=?, phone=?, specialty=? WHERE id=?",
                (name, phone, specialty, photog_id),
            )
            if cur.rowcount == 0:
                raise KeyError("Photographer not found.")
            return dict(conn.execute("SELECT * FROM photographers WHERE id = ?", (photog_id,)).fetchone())

    def delete_photographer(self, photog_id: int) -> None:
        with self.connect() as conn:
            in_use = conn.execute("SELECT COUNT(*) FROM bookings WHERE photographer_id = ?", (photog_id,)).fetchone()[0]
            if in_use > 0:
                raise ValueError("Cannot delete photographer: photographer is assigned to existing bookings.")
            conn.execute("DELETE FROM users WHERE role = 'Photographer' AND linked_id = ?", (photog_id,))
            cur = conn.execute("DELETE FROM photographers WHERE id = ?", (photog_id,))
            if cur.rowcount == 0:
                raise KeyError("Photographer not found.")

    # ---------------- Booking & Conflict-Free Scheduling (FR-4.x, 5.x, 6.x) ----------------
    def _check_photographer_conflict(
        self,
        conn: sqlite3.Connection,
        photographer_id: int,
        shoot_date: str,
        start_min: int,
        duration_hours: float,
        exclude_booking_id: int | None = None,
    ) -> None:
        duration_min = max(1, int(round(duration_hours * 60)))
        end_min = start_min + duration_min
        if end_min > 24 * 60:
            raise ValueError("Session cannot span past midnight (24:00) per single-day scheduling rule.")

        existing = conn.execute(
            """
            SELECT b.id, b.start_time, p.duration_hours, c.name AS client_name
            FROM bookings b
            JOIN packages p ON b.package_id = p.id
            JOIN clients c ON b.client_id = c.id
            WHERE b.photographer_id = ?
              AND b.shoot_date = ?
              AND b.status != 'Cancelled'
              AND (? IS NULL OR b.id != ?)
            """,
            (photographer_id, shoot_date, exclude_booking_id, exclude_booking_id),
        ).fetchall()

        for row in existing:
            ex_start = parse_iso_time_minutes(row["start_time"])
            ex_end = ex_start + max(1, int(round(float(row["duration_hours"]) * 60)))
            if start_min < ex_end and ex_start < end_min:
                raise ValueError(
                    f"Photographer conflict on {shoot_date}: already booked from "
                    f"{format_minutes(ex_start)} to {format_minutes(ex_end)} ({row['client_name']})."
                )

    def list_bookings(
        self,
        status: str = "All",
        query: str = "",
        client_id: int | None = None,
        photographer_id: int | None = None,
    ) -> list[dict[str, Any]]:
        status = str(status or "All").strip()
        q = query.strip()
        like = f"%{q}%"
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT b.*,
                       c.name AS client_name, c.phone AS client_phone, c.email AS client_email,
                       p.name AS package_name, p.price AS package_price, p.duration_hours,
                       ph.name AS photographer_name, ph.specialty AS photographer_specialty,
                       ROUND(MAX(0, b.total_amount - b.paid_amount), 2) AS balance
                FROM bookings b
                JOIN clients c ON b.client_id = c.id
                JOIN packages p ON b.package_id = p.id
                JOIN photographers ph ON b.photographer_id = ph.id
                WHERE (? = 'All' OR ? = '' OR b.status = ?)
                  AND (? IS NULL OR b.client_id = ?)
                  AND (? IS NULL OR b.photographer_id = ?)
                  AND (? = '' OR c.name LIKE ? OR p.name LIKE ? OR ph.name LIKE ? OR b.location LIKE ? OR b.shoot_date LIKE ?)
                ORDER BY b.shoot_date DESC, b.start_time DESC, b.id DESC
                """,
                (
                    status,
                    status,
                    status,
                    client_id,
                    client_id,
                    photographer_id,
                    photographer_id,
                    q,
                    like,
                    like,
                    like,
                    like,
                    like,
                ),
            ).fetchall()
            return [dict(r) for r in rows]

    def create_booking(
        self,
        client_id: int,
        package_id: int,
        photographer_id: int,
        shoot_date: str,
        start_time: str,
        location: str,
        status: str = "Pending",
        paid_amount: float = 0.0,
        require_future_date: bool = False,
    ) -> dict[str, Any]:
        parsed_date = parse_iso_date(shoot_date)
        if require_future_date and parsed_date < date.today():
            raise ValueError("Shoot date cannot be in the past.")
        start_min = parse_iso_time_minutes(start_time)
        location = str(location or "").strip()
        if not location:
            raise ValueError("Shoot location is required.")
        status = str(status or "Pending").strip()
        if status not in BOOKING_STATUSES:
            raise ValueError(f"Status must be one of: {', '.join(BOOKING_STATUSES)}.")

        with self.connect() as conn:
            if not conn.execute("SELECT 1 FROM clients WHERE id = ?", (client_id,)).fetchone():
                raise ValueError("Selected client does not exist.")
            pkg = conn.execute("SELECT id, price, duration_hours FROM packages WHERE id = ?", (package_id,)).fetchone()
            if not pkg:
                raise ValueError("Selected package does not exist.")
            if not conn.execute("SELECT 1 FROM photographers WHERE id = ?", (photographer_id,)).fetchone():
                raise ValueError("Selected photographer does not exist.")

            total_amount = round(float(pkg["price"]), 2)
            paid_val = round(float(paid_amount), 2)
            if paid_val < 0 or paid_val > total_amount:
                raise ValueError(f"Paid amount must be between $0.00 and ${total_amount:.2f}.")

            if status != "Cancelled":
                self._check_photographer_conflict(
                    conn,
                    photographer_id=photographer_id,
                    shoot_date=parsed_date.isoformat(),
                    start_min=start_min,
                    duration_hours=float(pkg["duration_hours"]),
                )

            cur = conn.execute(
                """
                INSERT INTO bookings (
                    client_id, package_id, photographer_id,
                    shoot_date, start_time, location, status, total_amount, paid_amount
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    client_id,
                    package_id,
                    photographer_id,
                    parsed_date.isoformat(),
                    format_minutes(start_min),
                    location,
                    status,
                    total_amount,
                    paid_val,
                ),
            )
            booking_id = cur.lastrowid
        return self.get_booking(booking_id)

    def get_booking(self, booking_id: int) -> dict[str, Any]:
        with self.connect() as conn:
            row = conn.execute(
                """
                SELECT b.*,
                       c.name AS client_name, c.phone AS client_phone, c.email AS client_email,
                       p.name AS package_name, p.price AS package_price, p.duration_hours,
                       ph.name AS photographer_name, ph.specialty AS photographer_specialty,
                       ROUND(MAX(0, b.total_amount - b.paid_amount), 2) AS balance
                FROM bookings b
                JOIN clients c ON b.client_id = c.id
                JOIN packages p ON b.package_id = p.id
                JOIN photographers ph ON b.photographer_id = ph.id
                WHERE b.id = ?
                """,
                (booking_id,),
            ).fetchone()
            if not row:
                raise KeyError("Booking not found.")
            return dict(row)

    def update_booking(
        self,
        booking_id: int,
        client_id: int,
        package_id: int,
        photographer_id: int,
        shoot_date: str,
        start_time: str,
        location: str,
        status: str,
        paid_amount: float,
    ) -> dict[str, Any]:
        parsed_date = parse_iso_date(shoot_date)
        start_min = parse_iso_time_minutes(start_time)
        location = str(location or "").strip()
        if not location:
            raise ValueError("Shoot location is required.")
        status = str(status or "").strip()
        if status not in BOOKING_STATUSES:
            raise ValueError(f"Status must be one of: {', '.join(BOOKING_STATUSES)}.")

        with self.connect() as conn:
            if not conn.execute("SELECT 1 FROM bookings WHERE id = ?", (booking_id,)).fetchone():
                raise KeyError("Booking not found.")
            if not conn.execute("SELECT 1 FROM clients WHERE id = ?", (client_id,)).fetchone():
                raise ValueError("Selected client does not exist.")
            pkg = conn.execute("SELECT id, price, duration_hours FROM packages WHERE id = ?", (package_id,)).fetchone()
            if not pkg:
                raise ValueError("Selected package does not exist.")
            if not conn.execute("SELECT 1 FROM photographers WHERE id = ?", (photographer_id,)).fetchone():
                raise ValueError("Selected photographer does not exist.")

            total_amount = round(float(pkg["price"]), 2)
            paid_val = round(float(paid_amount), 2)
            if paid_val < 0 or paid_val > total_amount:
                raise ValueError(f"Paid amount must be between $0.00 and ${total_amount:.2f}.")

            if status != "Cancelled":
                self._check_photographer_conflict(
                    conn,
                    photographer_id=photographer_id,
                    shoot_date=parsed_date.isoformat(),
                    start_min=start_min,
                    duration_hours=float(pkg["duration_hours"]),
                    exclude_booking_id=booking_id,
                )

            conn.execute(
                """
                UPDATE bookings
                SET client_id=?, package_id=?, photographer_id=?,
                    shoot_date=?, start_time=?, location=?, status=?,
                    total_amount=?, paid_amount=?
                WHERE id=?
                """,
                (
                    client_id,
                    package_id,
                    photographer_id,
                    parsed_date.isoformat(),
                    format_minutes(start_min),
                    location,
                    status,
                    total_amount,
                    paid_val,
                    booking_id,
                ),
            )
        return self.get_booking(booking_id)

    def delete_booking(self, booking_id: int) -> None:
        with self.connect() as conn:
            cur = conn.execute("DELETE FROM bookings WHERE id = ?", (booking_id,))
            if cur.rowcount == 0:
                raise KeyError("Booking not found.")

    # ---------------- Client Portal Actions (FR-5.x) ----------------
    def request_client_booking(
        self,
        client_id: int,
        package_id: int,
        photographer_id: int,
        shoot_date: str,
        start_time: str,
        location: str,
    ) -> dict[str, Any]:
        return self.create_booking(
            client_id=client_id,
            package_id=package_id,
            photographer_id=photographer_id,
            shoot_date=shoot_date,
            start_time=start_time,
            location=location,
            status="Pending",
            paid_amount=0.0,
            require_future_date=True,
        )

    def cancel_client_booking(self, client_id: int, booking_id: int) -> dict[str, Any]:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM bookings WHERE id = ?", (booking_id,)).fetchone()
            if not row:
                raise KeyError("Booking not found.")
            if int(row["client_id"]) != int(client_id):
                raise PermissionError("You can only cancel your own bookings.")
            if row["status"] not in ("Pending", "Confirmed"):
                raise ValueError("Only Pending or Confirmed bookings can be cancelled.")
            conn.execute("UPDATE bookings SET status = 'Cancelled' WHERE id = ?", (booking_id,))
        return self.get_booking(booking_id)

    # ---------------- Photographer Portal Actions (FR-6.x) ----------------
    def photographer_respond_booking(self, photographer_id: int, booking_id: int, action: str) -> dict[str, Any]:
        action = str(action or "").strip().lower()
        with self.connect() as conn:
            row = conn.execute(
                """
                SELECT b.*, p.duration_hours
                FROM bookings b
                JOIN packages p ON b.package_id = p.id
                WHERE b.id = ?
                """,
                (booking_id,),
            ).fetchone()
            if not row:
                raise KeyError("Booking not found.")
            if int(row["photographer_id"]) != int(photographer_id):
                raise PermissionError("You can only update bookings assigned to you.")

            if action == "accept":
                if row["status"] != "Pending":
                    raise ValueError("Only Pending requests can be accepted.")
                self._check_photographer_conflict(
                    conn,
                    photographer_id=photographer_id,
                    shoot_date=row["shoot_date"],
                    start_min=parse_iso_time_minutes(row["start_time"]),
                    duration_hours=float(row["duration_hours"]),
                    exclude_booking_id=booking_id,
                )
                new_status = "Confirmed"
            elif action == "decline":
                if row["status"] != "Pending":
                    raise ValueError("Only Pending requests can be declined.")
                new_status = "Cancelled"
            elif action == "complete":
                if row["status"] != "Confirmed":
                    raise ValueError("Only Confirmed sessions can be marked Completed.")
                new_status = "Completed"
            else:
                raise ValueError("Invalid photographer action.")

            conn.execute("UPDATE bookings SET status = ? WHERE id = ?", (new_status, booking_id))
        return self.get_booking(booking_id)

    # ---------------- Dashboard & CSV Export (FR-7.x) ----------------
    def get_admin_dashboard(self) -> dict[str, Any]:
        today_str = date.today().isoformat()
        with self.connect() as conn:
            clients_count = conn.execute("SELECT COUNT(*) FROM clients").fetchone()[0]
            stats = conn.execute(
                """
                SELECT
                    COUNT(*) AS bookings_count,
                    COALESCE(SUM(CASE WHEN status IN ('Pending', 'Confirmed') AND shoot_date >= ? THEN 1 ELSE 0 END), 0) AS upcoming_shoots,
                    COALESCE(SUM(CASE WHEN status != 'Cancelled' THEN paid_amount ELSE 0 END), 0) AS revenue_collected,
                    COALESCE(SUM(CASE WHEN status != 'Cancelled' THEN MAX(0, total_amount - paid_amount) ELSE 0 END), 0) AS outstanding_balance
                FROM bookings
                """,
                (today_str,),
            ).fetchone()

            upcoming = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT b.*,
                           c.name AS client_name, c.phone AS client_phone,
                           p.name AS package_name, p.duration_hours,
                           ph.name AS photographer_name,
                           ROUND(MAX(0, b.total_amount - b.paid_amount), 2) AS balance
                    FROM bookings b
                    JOIN clients c ON b.client_id = c.id
                    JOIN packages p ON b.package_id = p.id
                    JOIN photographers ph ON b.photographer_id = ph.id
                    WHERE b.status IN ('Pending', 'Confirmed')
                      AND b.shoot_date >= ?
                    ORDER BY b.shoot_date ASC, b.start_time ASC
                    """,
                    (today_str,),
                ).fetchall()
            ]
            return {
                "stats": {
                    "clients_count": int(clients_count),
                    "bookings_count": int(stats["bookings_count"]),
                    "upcoming_shoots": int(stats["upcoming_shoots"]),
                    "revenue_collected": round(float(stats["revenue_collected"]), 2),
                    "outstanding_balance": round(float(stats["outstanding_balance"]), 2),
                },
                "upcoming": upcoming,
            }

    def get_role_summary(self, role: str, linked_id: int | None) -> dict[str, int]:
        if role == "Client":
            col = "client_id"
        elif role == "Photographer":
            col = "photographer_id"
        else:
            return {"total": 0, "pending": 0, "confirmed": 0, "completed": 0, "cancelled": 0}

        with self.connect() as conn:
            row = conn.execute(
                f"""
                SELECT
                    COUNT(*) AS total,
                    COALESCE(SUM(CASE WHEN status = 'Pending' THEN 1 ELSE 0 END), 0) AS pending,
                    COALESCE(SUM(CASE WHEN status = 'Confirmed' THEN 1 ELSE 0 END), 0) AS confirmed,
                    COALESCE(SUM(CASE WHEN status = 'Completed' THEN 1 ELSE 0 END), 0) AS completed,
                    COALESCE(SUM(CASE WHEN status = 'Cancelled' THEN 1 ELSE 0 END), 0) AS cancelled
                FROM bookings
                WHERE {col} = ?
                """,
                (linked_id,),
            ).fetchone()
            return {k: int(row[k]) for k in ("total", "pending", "confirmed", "completed", "cancelled")}

    def export_bookings_csv(self, filepath: str | Path, bookings: list[dict[str, Any]] | None = None) -> int:
        rows = bookings if bookings is not None else self.list_bookings()
        if not rows:
            raise ValueError("No bookings data available to export.")

        target = Path(filepath)
        target.parent.mkdir(parents=True, exist_ok=True)
        headers = [
            "Booking ID",
            "Client",
            "Client Phone",
            "Package",
            "Duration (hrs)",
            "Photographer",
            "Date",
            "Start Time",
            "Location",
            "Status",
            "Total Amount",
            "Paid Amount",
            "Balance",
        ]
        with target.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.writer(fh)
            writer.writerow(headers)
            for b in rows:
                writer.writerow(
                    [
                        b["id"],
                        b["client_name"],
                        b["client_phone"],
                        b["package_name"],
                        b["duration_hours"],
                        b["photographer_name"],
                        b["shoot_date"],
                        b["start_time"],
                        b["location"],
                        b["status"],
                        f"{float(b['total_amount']):.2f}",
                        f"{float(b['paid_amount']):.2f}",
                        f"{float(b['balance']):.2f}",
                    ]
                )
        return len(rows)
