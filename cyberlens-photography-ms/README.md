# CyberLens // Photography Service Management System (PSMS)

A cyberpunk-themed **Photography Service Management System (PSMS)** implemented strictly per the **SRS v1.0** specification, featuring an offline **Python + Tkinter + SQLite** desktop edition (packaged as a single Windows `.exe`) and a responsive **HTML5 + CSS3 + JavaScript** (`localStorage`) web edition.

## Architecture & Tech Stack
- **Desktop Edition (Python Standard Library only + PyInstaller):**
  - `psms_backend.py`: Layered business logic & SQLite persistence (`sqlite3`, `hashlib` SHA-256 password hashing, `csv` export, ISO 8601 date/time validation, and duration-based photographer overlap detection).
  - `theme.py`: Cyberpunk dark neon theme, `ttk` styling, and HUD KPI widgets.
  - `app_tk.py`: Role-Based Access Control (RBAC) Tkinter UI for **Admin**, **Client**, and **Photographer** portals, plus Login & Client Self-Registration.
  - `main.py`: Desktop entrypoint.
- **Web Edition (Standalone HTML5 / CSS3 / JavaScript):**
  - `web/index.html`, `web/styles.css`, `web/app.js`: Fully responsive cyberpunk web application backed by browser `localStorage`, supporting Admin / Client / Photographer RBAC, Client registration, conflict detection, CSV export, and Reset to Demo Data.

## Default Demo Credentials
- **Admin:** `admin` / `admin123`
- **Client:** `client1` / `client123`
- **Photographer:** `photo1` / `photo123`

## Run from Source
```powershell
python main.py
```
To open the Web Edition directly, open `web/index.html` in any modern browser (or click **OPEN WEB EDITION** on the desktop app).

## Run Automated SRS Verification Tests
```powershell
python -m unittest discover -s tests -v
```

## Build Standalone Windows `.exe`
```powershell
pyinstaller --noconfirm --onefile --windowed --name CyberLens_PSMS --add-data "web;web" main.py
```
The compiled executable is created at `dist/CyberLens_PSMS.exe`.
