"""Application entrypoint for the offline Cyberpunk Tkinter PSMS desktop edition."""

from __future__ import annotations

from app_tk import PSMSDesktopApp
from psms_backend import PSMSBackend


def main() -> None:
    backend = PSMSBackend()
    app = PSMSDesktopApp(backend=backend)
    app.run()


if __name__ == "__main__":
    main()
