"""Comprehensive SRS verification test suite for CyberLens PSMS."""

from __future__ import annotations

import csv
import sqlite3
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app_tk import PSMSDesktopApp  # noqa: E402
from psms_backend import PSMSBackend, hash_password  # noqa: E402


class SRSVerificationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "test_psms.db"
        self.backend = PSMSBackend(self.db_path)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_auth_sha256_and_rbac(self) -> None:
        # FR-1.1 & NFR 3.3.8: SHA-256 stored in SQLite
        conn = sqlite3.connect(self.db_path)
        row = conn.execute("SELECT password_hash FROM users WHERE username = 'admin'").fetchone()
        conn.close()
        self.assertEqual(row[0], hash_password("admin123"))

        admin = self.backend.authenticate("Admin", "admin", "admin123")
        self.assertEqual(admin["role"], "Admin")

        # FR-1.2: invalid role or password rejected
        with self.assertRaises(ValueError):
            self.backend.authenticate("Client", "admin", "admin123")
        with self.assertRaises(ValueError):
            self.backend.authenticate("Admin", "admin", "wrong")

    def test_client_self_registration_and_validation(self) -> None:
        # FR-1.5 validation checks
        with self.assertRaises(ValueError):
            self.backend.register_client("", "a@b.com", "usr1", "pass12")
        with self.assertRaises(ValueError):
            self.backend.register_client("Test", "bad-email", "usr1", "pass12")
        with self.assertRaises(ValueError):
            self.backend.register_client("Test", "a@b.com", "ab", "pass12")
        with self.assertRaises(ValueError):
            self.backend.register_client("Test", "a@b.com", "usr1", "123")

        sess = self.backend.register_client("Kira Neon", "kira@neon.io", "kiraneon", "secret99", "9991112222", "Sector 7")
        self.assertEqual(sess["role"], "Client")
        self.assertIsNotNone(sess["linked_id"])

        with self.assertRaises(ValueError):
            self.backend.register_client("Dup", "dup@neon.io", "kiraneon", "secret99")

    def test_photographer_auto_login_and_fk_delete_blocks(self) -> None:
        # FR-1.6: auto-create photographer login
        ph = self.backend.create_photographer("Vex Vega", "555-7777", "Night Neon", username="", password="vex999")
        sess = self.backend.authenticate("Photographer", ph["username"], "vex999")
        self.assertEqual(sess["linked_id"], ph["id"])

        # FR-2.3 & FR-3.4: cannot delete client/package/photographer used by bookings
        with self.assertRaises(ValueError):
            self.backend.delete_client(1)
        with self.assertRaises(ValueError):
            self.backend.delete_package(1)
        with self.assertRaises(ValueError):
            self.backend.delete_photographer(1)

        # Can delete unused photographer cleanly
        self.backend.delete_photographer(ph["id"])

    def test_package_validation(self) -> None:
        # FR-3.2: price >= 0 and duration > 0
        with self.assertRaises(ValueError):
            self.backend.create_package("Free Bad", "desc", -10, 2)
        with self.assertRaises(ValueError):
            self.backend.create_package("Zero Dur", "desc", 100, 0)
        pkg = self.backend.create_package("Promo Mini", "Quick shoot", 0, 1.5)
        self.assertEqual(pkg["price"], 0.0)
        self.backend.delete_package(pkg["id"])

    def test_booking_conflict_and_payment_rules(self) -> None:
        future_day = (date.today() + timedelta(days=10)).isoformat()
        # Package 1 is 2.0 hours ($350)
        b1 = self.backend.create_booking(1, 1, 2, future_day, "14:00", "Studio A", "Confirmed", 100.0)
        self.assertEqual(b1["total_amount"], 350.0)
        self.assertEqual(b1["balance"], 250.0)

        # FR-4.4: paid amount out of range rejected
        with self.assertRaises(ValueError):
            self.backend.create_booking(1, 1, 3, future_day, "14:00", "Studio B", "Pending", -1.0)
        with self.assertRaises(ValueError):
            self.backend.create_booking(1, 1, 3, future_day, "14:00", "Studio B", "Pending", 500.0)

        # FR-4.3: overlapping slot for same photographer rejected (14:00-16:00 overlaps 15:00-17:00)
        with self.assertRaises(ValueError):
            self.backend.create_booking(2, 1, 2, future_day, "15:00", "Studio B", "Pending", 0.0)

        # Back-to-back slot 16:00-18:00 succeeds
        b2 = self.backend.create_booking(2, 1, 2, future_day, "16:00", "Studio B", "Pending", 0.0)
        self.assertEqual(b2["start_time"], "16:00")

    def test_client_and_photographer_portals_and_csv(self) -> None:
        past_day = (date.today() - timedelta(days=2)).isoformat()
        next_day = (date.today() + timedelta(days=15)).isoformat()

        # FR-5.3: past date rejected for client
        with self.assertRaises(ValueError):
            self.backend.request_client_booking(1, 1, 3, past_day, "11:00", "Rooftop")

        req = self.backend.request_client_booking(1, 1, 3, next_day, "11:00", "Rooftop")
        self.assertEqual(req["status"], "Pending")

        # Wrong photographer cannot accept
        with self.assertRaises(PermissionError):
            self.backend.photographer_respond_booking(2, req["id"], "accept")

        # Assigned photographer accepts -> Confirmed -> Completed
        confirmed = self.backend.photographer_respond_booking(3, req["id"], "accept")
        self.assertEqual(confirmed["status"], "Confirmed")
        completed = self.backend.photographer_respond_booking(3, req["id"], "complete")
        self.assertEqual(completed["status"], "Completed")

        # FR-7.3: CSV export
        csv_path = Path(self.tmp.name) / "export.csv"
        count = self.backend.export_bookings_csv(csv_path)
        self.assertGreaterEqual(count, 5)
        with csv_path.open("r", encoding="utf-8") as fh:
            rows = list(csv.reader(fh))
        self.assertEqual(rows[0][0], "Booking ID")
        self.assertEqual(len(rows), count + 1)

    def test_tkinter_all_roles_smoke(self) -> None:
        app = PSMSDesktopApp(backend=self.backend)
        try:
            for role, user, pw, pages in [
                ("Admin", "admin", "admin123", ["admin_dashboard", "admin_bookings", "admin_clients", "admin_packages", "admin_photographers"]),
                ("Client", "client1", "client123", ["client_home", "client_book", "client_bookings"]),
                ("Photographer", "photo1", "photo123", ["photo_home", "photo_schedule"]),
            ]:
                app.session = self.backend.authenticate(role, user, pw)
                app.show_portal_shell()
                for page in pages:
                    app.show_page(page)
                    app.root.update_idletasks()
        finally:
            app.root.destroy()

    def test_web_edition_files_present(self) -> None:
        html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        css = (ROOT / "web" / "styles.css").read_text(encoding="utf-8")
        js = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        self.assertIn('href="styles.css"', html)
        self.assertIn('src="app.js"', html)
        self.assertIn("--cyan", css)
        self.assertIn("localStorage", js)
        self.assertIn("checkOverlap", js)
        self.assertIn("exportCsv", js)
        self.assertIn("resetDemoStore", js)


if __name__ == "__main__":
    unittest.main(verbosity=2)
