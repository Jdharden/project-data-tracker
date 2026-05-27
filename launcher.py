"""
Project/Data Tracker — desktop launcher.

This is the entry point for the macOS .app bundle (and the cross-platform
PyInstaller build). It does three things:

  1. Picks a free local port and starts the Flask server in a daemon thread.
  2. Opens the user's default browser at the served URL.
  3. Shows a small Tk control window with "Open in Browser", "Show data
     folder", and "Quit" buttons — equivalent to Tabula's launcher UI.

Closing the window or clicking Quit hard-exits the process so the server
goes with it.
"""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path


# ---------------------------------------------------------------------------
# Networking helpers
# ---------------------------------------------------------------------------


def _pick_port(preferred: int = 5000) -> int:
    """Use `preferred` if it's free; otherwise let the OS choose one."""
    s = socket.socket()
    try:
        s.bind(("127.0.0.1", preferred))
        s.close()
        return preferred
    except OSError:
        s.close()
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        s.close()
        return port


def _wait_for_server(port: int, timeout_s: float = 5.0) -> bool:
    """Poll the port until it accepts a connection, or give up."""
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                return True
        except OSError:
            time.sleep(0.1)
    return False


# ---------------------------------------------------------------------------
# Filesystem helpers
# ---------------------------------------------------------------------------


def _reveal_in_finder(path: Path) -> None:
    """Open `path` in the system file browser. macOS-first, then fall back."""
    p = str(path)
    try:
        if sys.platform == "darwin":
            subprocess.Popen(["open", p])
        elif sys.platform.startswith("win"):
            os.startfile(p)  # type: ignore[attr-defined]
        else:
            subprocess.Popen(["xdg-open", p])
    except Exception as exc:  # pragma: no cover - best effort
        print(f"[launcher] could not reveal {p}: {exc}", file=sys.stderr)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main() -> int:
    # Import here so that `_default_data_dir()` runs after we've potentially
    # set environment variables (none yet, but kept for forward-compat).
    from app import app, DATA_DIR

    # 5050 instead of 5000 — recent macOS versions reserve 5000 for the
    # AirPlay Receiver service, which silently steals the port without
    # erroring. If 5050 is somehow also taken, _pick_port falls back to
    # an OS-assigned ephemeral port.
    port = _pick_port(5050)
    url = f"http://127.0.0.1:{port}"

    def run_server() -> None:
        # Use_reloader must be False here — Flask's reloader spawns a child
        # process which conflicts with the launcher window.
        app.run(host="127.0.0.1", port=port, debug=False, use_reloader=False)

    threading.Thread(target=run_server, daemon=True).start()

    if not _wait_for_server(port):
        # Server didn't come up — surface that clearly and bail out.
        _show_fatal(
            f"Project/Data Tracker failed to start the local server on port {port}.\n"
            "Check the console output for details."
        )
        return 1

    webbrowser.open(url)
    _show_control_window(url, DATA_DIR)
    return 0


def _show_control_window(url: str, data_dir: Path) -> None:
    """The little Tabula-style control panel."""
    import tkinter as tk

    BG = "#ffffff"
    NAVY = "#033C73"
    BODY = "#495057"
    MUTED = "#868e96"
    CERULEAN = "#2FA4E7"
    MONO = ("Courier New", 12)
    MONO_BOLD = ("Courier New", 18, "bold")
    MONO_SMALL = ("Courier New", 10)

    root = tk.Tk()
    root.title("Project/Data Tracker")
    root.configure(bg=BG)
    try:
        root.geometry("460x230")
        root.resizable(False, False)
    except tk.TclError:
        pass

    container = tk.Frame(root, bg=BG, padx=24, pady=20)
    container.pack(fill="both", expand=True)

    tk.Label(
        container, text="Project/Data Tracker", font=MONO_BOLD, fg=NAVY, bg=BG
    ).pack(anchor="w")

    tk.Label(
        container,
        text=f"Running at {url}",
        font=MONO,
        fg=BODY,
        bg=BG,
    ).pack(anchor="w", pady=(6, 2))

    tk.Label(
        container,
        text=f"Data folder: {data_dir}",
        font=MONO_SMALL,
        fg=MUTED,
        bg=BG,
        wraplength=410,
        justify="left",
    ).pack(anchor="w", pady=(0, 14))

    btn_row = tk.Frame(container, bg=BG)
    btn_row.pack(anchor="w")

    def quit_app() -> None:
        try:
            root.destroy()
        finally:
            os._exit(0)

    def make_btn(parent, text, command, primary=False):
        return tk.Button(
            parent,
            text=text,
            command=command,
            font=MONO,
            padx=12,
            pady=4,
            bg=CERULEAN if primary else "#f8f9fa",
            fg="#ffffff" if primary else BODY,
            activebackground=CERULEAN if primary else "#e9ecef",
            activeforeground="#ffffff" if primary else BODY,
            relief="flat",
            borderwidth=0,
            highlightthickness=1,
            highlightbackground="#dee2e6",
            cursor="hand2",
        )

    make_btn(btn_row, "Open in Browser", lambda: webbrowser.open(url), primary=True).pack(
        side="left", padx=(0, 8)
    )
    make_btn(
        btn_row, "Show Data Folder", lambda: _reveal_in_finder(data_dir)
    ).pack(side="left", padx=(0, 8))
    make_btn(btn_row, "Quit", quit_app).pack(side="left")

    tk.Label(
        container,
        text="Closing this window quits the app.",
        font=MONO_SMALL,
        fg=MUTED,
        bg=BG,
    ).pack(anchor="w", pady=(14, 0))

    root.protocol("WM_DELETE_WINDOW", quit_app)
    # On macOS, bring the window to the front on launch.
    try:
        root.lift()
        root.attributes("-topmost", True)
        root.after(500, lambda: root.attributes("-topmost", False))
    except tk.TclError:
        pass
    root.mainloop()


def _show_fatal(message: str) -> None:
    """Show a blocking error dialog before exiting."""
    try:
        import tkinter as tk
        from tkinter import messagebox

        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("Project/Data Tracker", message)
        root.destroy()
    except Exception:
        print(message, file=sys.stderr)


if __name__ == "__main__":
    sys.exit(main())
