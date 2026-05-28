# Project/Data Tracker

A small local app for tracking your FOIA requests (and similar long-running
record requests). Each request is stored as a single Markdown file with YAML
frontmatter, so the underlying data is human-readable, easy to back up, and
trivial to version-control.

The UI is themed after the **Cerulean** Bootswatch theme and uses
**Courier New** throughout, like an old-school records terminal.

> **Note on the name.** The display name is `Project/Data Tracker` — that's
> what you see in the nav bar, browser tab, Finder, and Dock. On disk the
> bundle is named `Project-Data Tracker.app` because `/` is a path separator
> on macOS. Same goes for the data folder: `~/Documents/Project Data Tracker/`
> (no slash) instead of `~/Documents/Project/Data Tracker/`.

## Features

- Browse all requests in a sortable table
- Filter by **Project**, **Status**, **Overdue only**, or free-text search
- Status workflow: Sent → Pending → Processing → Received
- Per-request fields: Title, Project, Request Sent, Last Updated, Details,
  Contact Person, ETA, Statutory Deadline, Status
- **Statutory clock** — automatically computes the federal FOIA 20-working-day
  deadline from the request-sent date, flags overdue requests in red, and
  shows "X days left" badges (green / amber / red) on the table. Override
  the deadline per-request when state law or an extension applies.
- **Attachments** — upload one or more files per request (agency responses,
  receipts, fee waivers). Files are stored alongside the markdown so the
  whole project folder is self-contained. Deletes are soft (moved to a
  `_trash/` subfolder, not unlinked).
- Each edit automatically appends an entry to a `## Change Log`
  section inside the request's Markdown file — including file uploads
  and deletions.
- Add a new project just by typing its name in the form.
- Runs at `http://localhost:5050` — just open it in your browser, like Tabula.

## Will it run on this Mac?

Before going through the full setup on a new machine, run the preflight
check:

```bash
./check.sh
```

It probes for Python 3, tkinter, port 5050, and the macOS-specific
AirPlay-on-port-5000 collision, then tells you which of the three run
modes (`./run.command`, `./build_app.sh`, or `python3 app.py`) will
actually work on that Mac. If anything's missing, it prints the exact
command to fix it (`brew install python-tk`, etc.).

## Setup — two ways to run it

### A1. The fast path on macOS — `run.command`

Double-click `run.command` from Finder. On first run it creates a local
`.venv/`, installs Flask + markdown + PyYAML into it, then launches the
desktop UI (Tk control window + browser). On subsequent runs the setup
is skipped and the app comes up in a couple of seconds.

This is the lowest-ceremony way to use it — no terminal commands, no
PyInstaller build, no Gatekeeper warning, no `source .venv/bin/activate`
each time. The trade-off is that `run.command` opens a Terminal window
in the background while the app is running; closing that window also
closes the app.

### A2. As a double-clickable Mac app (Tabula-style)

```bash
cd foia-organizer
./build_app.sh
```

That produces `dist/Project-Data Tracker.app`. Drag it to `/Applications`,
or just double-click it from `dist/`. A small control window opens
showing the URL plus "Open in Browser", "Show Data Folder", and "Quit"
buttons; the browser opens automatically. Closing the window quits the
app.

When run as a bundle, your data lives at:

    ~/Documents/Project Data Tracker/foia-requests/

(See the "Picking a different data folder" section below to point it
somewhere else.)

The build script installs **PyInstaller** if you don't already have it.
The first build takes ~30 seconds.

### B. From the terminal as a Python script (developer mode)

```bash
cd foia-organizer

# Create a virtualenv (required on modern macOS — see note below)
python3 -m venv .venv
source .venv/bin/activate

pip install -r requirements.txt
python3 app.py            # or: python3 launcher.py for the windowed UX
```

Then open <http://localhost:5050> in your browser.
To stop, press `Ctrl+C` in the terminal.

In this mode the data lives in `foia-requests/` next to `app.py`, the
same place the sample requests ship.

> **Why a virtualenv?** Recent macOS (and Homebrew Python, and most modern
> Linux distros) follow PEP 668 and refuse to let `pip` install packages
> into the system Python — you'll see `error: externally-managed-environment`.
> A venv sidesteps that cleanly. The `build_app.sh` script handles this
> automatically by creating its own `.build-venv/` if you haven't activated
> one already.
>
> On macOS and most Linux setups, the command is `python3` (not `python`).
> If `python3` isn't found either, install it from <https://www.python.org/downloads/>.

> **Why port 5050 instead of 5000?** macOS Monterey and later reserve port
> 5000 for the AirPlay Receiver service — it silently squats on the port
> without throwing an error, which makes the app *look* like it started but
> the browser tab won't load. 5050 avoids the collision. If you'd rather
> use a different port, change the constant at the bottom of `app.py` (or
> the `_pick_port(5050)` call in `launcher.py`).

### Picking a different data folder

Both modes honor a `PDT_DATA_DIR` environment variable (or the legacy
`FOIA_DATA_DIR`, still supported) that overrides the default location:

```bash
PDT_DATA_DIR=~/Dropbox/PDT python3 app.py
```

For the .app build, set the variable in `launchctl` and relaunch:

```bash
launchctl setenv PDT_DATA_DIR "$HOME/Dropbox/PDT"
open "/Applications/Project-Data Tracker.app"
```

## Statutory clock

By default, the deadline for a request is computed as
**`request_sent + 20 working days`** (Mon-Fri) — the federal FOIA rule.
On the index table the Deadline column shows:

| Indicator                | Meaning                                                     |
| ------------------------ | ----------------------------------------------------------- |
| `N d left` (green)       | More than 5 working days until the deadline                 |
| `N d left` (amber)       | 0–5 working days remaining                                  |
| `OVERDUE N d` (red row)  | Deadline has passed and status is not Received              |
| `Closed`                 | Request is marked Received                                  |
| `—`                      | No request-sent date, so no deadline can be computed        |

To override the auto-computed deadline (state laws, extension letters, etc.),
fill in the **Statutory Deadline** field on the New/Edit form. The view page
shows `(auto)` next to the date when it's the default, and omits the marker
when you've set it explicitly. Federal holidays aren't modeled — override the
deadline by hand if one matters.

The top of the requests page shows a red `N overdue` pill, and an
**"Overdue only"** checkbox in the filter bar narrows the table to just
those requests.

## Attachments

From any request's view page, use the **Choose file(s) to attach** form to
upload one or more files. They're saved next to the markdown file:

```
foia-requests/
└── police-misconduct/
    ├── police-misconduct-bodycam-policy-2026-01-12.md
    └── _attachments/
        └── police-misconduct-bodycam-policy-2026-01-12/
            ├── agency-response-letter.pdf
            ├── fee-waiver-approval.pdf
            └── _trash/
                └── 20260526-044505-evidence-superseded.txt
```

Notes:

- Filenames are sanitized via `werkzeug.utils.secure_filename`.
- If a name collides with an existing attachment, a `-2`, `-3` … suffix is added.
- The default upload cap is **25 MB per submission**. Edit `MAX_UPLOAD_MB` in
  `app.py` to raise it (the limit guards against accidentally uploading a
  massive file and stalling the server).
- Deletes are soft — the file is moved to `_trash/` under the same folder so
  you can recover it. To purge for real, delete the `_trash/` folder by hand.
- When you change a request's project, the attachments folder moves with it.
  When you delete a request, the attachments folder goes with it.

## How a request file looks on disk

```markdown
---
id: police-misconduct-bodycam-policy-2026-01-12
title: Body-camera retention policy & training records
project: police-misconduct
contact_person: Sgt. M. Ortiz, Records Unit
request_sent: 2026-01-12
last_updated: 2026-05-10
eta: 2026-06-15
statutory_deadline: ''
status: Processing
---

## What was requested
...

## Change Log

- 2026-01-12: Request submitted (status: Sent).
- 2026-01-29: Acknowledgment received (status: Pending).
- 2026-02-04: Call with Sgt. Ortiz; partial scope confirmed (status: Processing).
- 2026-05-10: ETA pushed from 2026-04-15 to 2026-06-15.
```

You can edit these files in any text editor when the app isn't running
(or even while it is — they're re-read on every page load).

## Project layout

```
foia-organizer/
├── app.py                  # Flask routes + markdown read/write
├── launcher.py             # Desktop launcher (Tk control window + browser)
├── project_data_tracker.spec  # PyInstaller build spec
├── build_app.sh            # One-shot Mac/Linux/Windows bundler
├── requirements.txt        # Flask, markdown, PyYAML
├── requirements-dev.txt    # PyInstaller (only needed to build the .app)
├── templates/              # Jinja2 templates (base, index, form, view)
├── static/style.css        # Cerulean theme, Courier New
└── foia-requests/          # Sample data (when running from source)
```

When you build the .app and run it from `/Applications`, your live data
lives at `~/Documents/Project Data Tracker/foia-requests/` instead — the
`foia-requests/` folder inside the source tree is only used in
developer mode.

## Notes

- The app only listens on `localhost`, so nothing is exposed to your network.
- Sample requests are included so the table is non-empty on first launch.
  Delete or edit them as you like.
- Deleting a request through the UI removes the `.md` file **and** its
  attachments folder (including `_trash/`). The hard delete is intentional —
  if you'd prefer the request itself to soft-delete too, mirror the pattern
  in `delete_attachment` inside `app.py`.

## Contributing

Pull requests welcome. Things on the wish list (loosely ranked):

- Auto-open browser on launch (currently only the bundled `.app` does this;
  the dev-mode `python3 app.py` entry point doesn't)
- Calendar view of upcoming deadlines / ETAs
- CSV / JSON export
- Git auto-commit on every save (since the data is already markdown)
- Per-agency directory (store FOIA contact info once, reference per request)
- Code-signed and notarized macOS build via GitHub Actions

If you ship one of these, open a PR. If you'd like to discuss before
building, open an issue first.

## License

[MIT](LICENSE) — do whatever you want with this, just keep the copyright
notice. No warranty.
