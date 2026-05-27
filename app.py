"""
Project/Data Tracker
==============

A small Flask app for tracking FOIA requests. Each request is stored as a
single Markdown file with YAML frontmatter, so the data is human-readable,
git-friendly, and editable by hand if you ever want to.

Run it locally:

    pip install -r requirements.txt
    python3 app.py

Then open http://localhost:5050 in your browser.
"""

from __future__ import annotations

import os
import re
import sys
import datetime as dt
import shutil
from pathlib import Path
from typing import Optional

import yaml
import markdown as md
from flask import (
    Flask,
    abort,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
    flash,
)
from werkzeug.utils import secure_filename

# ---------------------------------------------------------------------------
# Paths and constants
# ---------------------------------------------------------------------------


def _is_frozen() -> bool:
    """True when running from a PyInstaller-built bundle (`.app` on macOS)."""
    return getattr(sys, "frozen", False)


def _resource_dir() -> Path:
    """Directory containing bundled resources (templates/, static/).

    PyInstaller extracts data files to `sys._MEIPASS` at runtime; when running
    from source we use the directory of this file.
    """
    if _is_frozen():
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parent


def _default_data_dir() -> Path:
    """Where the user's request files live.

    Resolution order:
      1. $PDT_DATA_DIR (or legacy $FOIA_DATA_DIR) — absolute or ~-expandable
      2. When frozen: ~/Documents/Project Data Tracker/foia-requests
      3. Otherwise: ./foia-requests next to app.py (developer mode)

    The on-disk folder is "Project Data Tracker" (no slash) because '/' is
    a path separator on macOS. The user-visible app name is still
    "Project/Data Tracker".
    """
    env = (
        os.environ.get("PDT_DATA_DIR", "")
        or os.environ.get("FOIA_DATA_DIR", "")
    ).strip()
    if env:
        return Path(env).expanduser()
    if _is_frozen():
        return Path.home() / "Documents" / "Project Data Tracker" / "foia-requests"
    return Path(__file__).resolve().parent / "foia-requests"


BASE_DIR = _resource_dir()
DATA_DIR = _default_data_dir()
DATA_DIR.mkdir(parents=True, exist_ok=True)

STATUSES = ["Sent", "Pending", "Processing", "Received"]

# Federal FOIA default. Override per-request via the form.
DEFAULT_STATUTORY_DAYS = 20

# Cap on a single uploaded file. The server-wide max for the whole request
# is set on the Flask config below.
MAX_UPLOAD_MB = 25

app = Flask(
    __name__,
    template_folder=str(BASE_DIR / "templates"),
    static_folder=str(BASE_DIR / "static"),
)
app.secret_key = "project-data-tracker-local-only"
app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_MB * 1024 * 1024

# ---------------------------------------------------------------------------
# Markdown file helpers
# ---------------------------------------------------------------------------

FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n(.*)$", re.DOTALL)


def slugify(value: str) -> str:
    value = value.strip().lower()
    value = re.sub(r"[^a-z0-9]+", "-", value)
    return value.strip("-") or "request"


def today() -> str:
    return dt.date.today().isoformat()


def _stringify(value) -> str:
    """Normalize a frontmatter value to a string.

    PyYAML auto-parses unquoted ISO dates into `datetime.date`/`datetime`
    objects. Keeping every field as a string downstream avoids type-mix
    bugs in sorting, filtering, and template rendering.
    """
    if value is None:
        return ""
    if isinstance(value, (dt.date, dt.datetime)):
        return value.isoformat()
    return str(value)


def parse_date(value: str) -> Optional[dt.date]:
    """Best-effort parse of YYYY-MM-DD into a date. Returns None on failure."""
    if not value:
        return None
    try:
        return dt.date.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def add_business_days(start: dt.date, days: int) -> dt.date:
    """Return start + N working days (Mon-Fri). Federal holidays are not
    modeled — if one matters, the user can override the deadline by hand."""
    current = start
    added = 0
    while added < days:
        current += dt.timedelta(days=1)
        if current.weekday() < 5:  # Mon-Fri
            added += 1
    return current


def compute_deadline_info(item: dict) -> dict:
    """Return a dict describing where this request stands relative to its
    statutory deadline.

    Keys:
        deadline:       ISO date string ('' if it can't be computed)
        is_explicit:    True if the user set the deadline themselves
        days_left:      int (negative = overdue), or None
        is_overdue:     True iff deadline < today and status != 'Received'
        urgency:        'received' | 'overdue' | 'tight' | 'ok' | 'unknown'
    """
    explicit = parse_date(item.get("statutory_deadline", ""))
    if explicit:
        deadline = explicit
        is_explicit = True
    else:
        sent = parse_date(item.get("request_sent", ""))
        if not sent:
            return {
                "deadline": "",
                "is_explicit": False,
                "days_left": None,
                "is_overdue": False,
                "urgency": "unknown",
            }
        deadline = add_business_days(sent, DEFAULT_STATUTORY_DAYS)
        is_explicit = False

    today_d = dt.date.today()
    days_left = (deadline - today_d).days
    status = item.get("status", "")

    if status == "Received":
        urgency = "received"
    elif days_left < 0:
        urgency = "overdue"
    elif days_left <= 5:
        urgency = "tight"
    else:
        urgency = "ok"

    return {
        "deadline": deadline.isoformat(),
        "is_explicit": is_explicit,
        "days_left": days_left,
        "is_overdue": status != "Received" and days_left < 0,
        "urgency": urgency,
    }


def parse_file(path: Path) -> dict:
    """Return a dict with all known fields plus the raw markdown body."""
    text = path.read_text(encoding="utf-8")
    match = FRONTMATTER_RE.match(text)
    if match:
        meta = yaml.safe_load(match.group(1)) or {}
        body = match.group(2)
    else:
        meta, body = {}, text

    item = {
        "id": _stringify(meta.get("id")) or path.stem,
        "title": _stringify(meta.get("title")) or path.stem,
        "project": _stringify(meta.get("project")) or path.parent.name,
        "contact_person": _stringify(meta.get("contact_person")),
        "request_sent": _stringify(meta.get("request_sent")),
        "last_updated": _stringify(meta.get("last_updated")),
        "eta": _stringify(meta.get("eta")),
        "statutory_deadline": _stringify(meta.get("statutory_deadline")),
        "status": _stringify(meta.get("status")) or "Sent",
        "details": body.strip(),
        "path": path,
    }
    item["deadline_info"] = compute_deadline_info(item)
    return item


def dump_file(path: Path, data: dict) -> None:
    """Write a request dict back to disk as Markdown + frontmatter."""
    frontmatter = {
        "id": data["id"],
        "title": data["title"],
        "project": data["project"],
        "contact_person": data.get("contact_person", ""),
        "request_sent": data.get("request_sent", ""),
        "last_updated": data.get("last_updated", today()),
        "eta": data.get("eta", ""),
        "statutory_deadline": data.get("statutory_deadline", ""),
        "status": data.get("status", "Sent"),
    }
    fm_text = yaml.safe_dump(frontmatter, sort_keys=False, allow_unicode=True).strip()
    body = data.get("details", "").strip()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"---\n{fm_text}\n---\n\n{body}\n", encoding="utf-8")


def load_all() -> list[dict]:
    items = []
    for md_path in DATA_DIR.glob("*/*.md"):
        try:
            items.append(parse_file(md_path))
        except Exception as exc:  # pragma: no cover - tolerate bad files
            print(f"[warn] could not parse {md_path}: {exc}")
    items.sort(key=lambda r: (r.get("last_updated") or "", r["id"]), reverse=True)
    return items


def find_one(request_id: str) -> Optional[dict]:
    for md_path in DATA_DIR.glob("*/*.md"):
        if md_path.stem == request_id:
            return parse_file(md_path)
    return None


def list_projects() -> list[str]:
    """Return the set of project names as they appear in the data.

    We pull from the parsed frontmatter rather than folder names so the
    dropdown values match the case shown in the table (folder names are
    slugified, e.g. 'Delayed' -> 'delayed').
    """
    projects = {r["project"] for r in load_all() if r["project"]}
    return sorted(projects, key=str.lower)


def append_changelog(body: str, entry: str) -> str:
    """Append a dated bullet under a '## Change Log' section, creating it if missing."""
    stamp = today()
    line = f"- {stamp}: {entry}"
    if "## Change Log" in body:
        return body.rstrip() + f"\n{line}\n"
    sep = "\n\n" if body.strip() else ""
    return f"{body.rstrip()}{sep}## Change Log\n\n{line}\n"


# ---------------------------------------------------------------------------
# Attachments
# ---------------------------------------------------------------------------


def attachments_dir(item: dict) -> Path:
    """The folder where this request's attachments live.

    Layout:  foia-requests/<project_slug>/_attachments/<request_id>/
    """
    return item["path"].parent / "_attachments" / item["id"]


def list_attachments(item: dict) -> list[dict]:
    folder = attachments_dir(item)
    if not folder.exists():
        return []
    files = []
    for p in sorted(folder.iterdir()):
        if p.is_dir() or p.name.startswith("."):
            continue
        stat = p.stat()
        files.append({
            "name": p.name,
            "size": stat.st_size,
            "size_human": _human_size(stat.st_size),
            "modified": dt.datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M"),
        })
    return files


def _human_size(n: int) -> str:
    size = float(n)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            if unit == "B":
                return f"{int(size):,} {unit}"
            return f"{size:,.1f} {unit}"
        size /= 1024
    return f"{n} B"


def safe_attachment_name(filename: str) -> str:
    """Sanitize an uploaded filename. Empty result becomes 'unnamed'."""
    name = secure_filename(filename or "")
    return name or "unnamed"


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@app.template_filter("md")
def render_markdown(text: str) -> str:
    return md.markdown(text or "", extensions=["fenced_code", "tables"])


@app.route("/")
def index():
    project_filter = request.args.get("project", "").strip()
    status_filter = request.args.get("status", "").strip()
    overdue_only = request.args.get("overdue") == "1"
    query = request.args.get("q", "").strip().lower()

    items = load_all()
    if project_filter:
        items = [r for r in items if r["project"] == project_filter]
    if status_filter:
        items = [r for r in items if r["status"] == status_filter]
    if overdue_only:
        items = [r for r in items if r["deadline_info"]["is_overdue"]]
    if query:
        items = [
            r
            for r in items
            if query in r["title"].lower()
            or query in r["details"].lower()
            or query in r["contact_person"].lower()
        ]

    overdue_count = sum(1 for r in load_all() if r["deadline_info"]["is_overdue"])

    return render_template(
        "index.html",
        items=items,
        projects=list_projects(),
        statuses=STATUSES,
        project_filter=project_filter,
        status_filter=status_filter,
        overdue_only=overdue_only,
        overdue_count=overdue_count,
        query=query,
        default_statutory_days=DEFAULT_STATUTORY_DAYS,
    )


@app.route("/new", methods=["GET", "POST"])
def new_request():
    if request.method == "POST":
        title = request.form.get("title", "").strip() or "Untitled request"
        project = request.form.get("project", "").strip() or "General"
        req_id = slugify(f"{project}-{title}-{today()}")

        # avoid collisions
        existing_ids = {r["id"] for r in load_all()}
        base_id = req_id
        i = 2
        while req_id in existing_ids:
            req_id = f"{base_id}-{i}"
            i += 1

        body = request.form.get("details", "").strip()
        body = append_changelog(body, f"Request created (status: {request.form.get('status','Sent')}).")

        data = {
            "id": req_id,
            "title": title,
            "project": project,
            "contact_person": request.form.get("contact_person", "").strip(),
            "request_sent": request.form.get("request_sent", "").strip() or today(),
            "last_updated": today(),
            "eta": request.form.get("eta", "").strip(),
            "statutory_deadline": request.form.get("statutory_deadline", "").strip(),
            "status": request.form.get("status", "Sent"),
            "details": body,
        }
        path = DATA_DIR / slugify(project) / f"{req_id}.md"
        dump_file(path, data)
        flash(f"Created request '{title}'.", "success")
        return redirect(url_for("view_request", request_id=req_id))

    return render_template(
        "form.html",
        item=None,
        projects=list_projects(),
        statuses=STATUSES,
        mode="new",
        default_statutory_days=DEFAULT_STATUTORY_DAYS,
    )


@app.route("/r/<request_id>")
def view_request(request_id: str):
    item = find_one(request_id)
    if not item:
        abort(404)
    attachments = list_attachments(item)
    return render_template(
        "view.html",
        item=item,
        attachments=attachments,
        max_upload_mb=MAX_UPLOAD_MB,
    )


@app.route("/r/<request_id>/edit", methods=["GET", "POST"])
def edit_request(request_id: str):
    item = find_one(request_id)
    if not item:
        abort(404)

    if request.method == "POST":
        changes = []
        new_title = request.form.get("title", "").strip() or item["title"]
        new_project = request.form.get("project", "").strip() or item["project"]
        new_status = request.form.get("status", item["status"])
        new_eta = request.form.get("eta", "").strip()
        new_deadline = request.form.get("statutory_deadline", "").strip()
        new_contact = request.form.get("contact_person", "").strip()
        new_sent = request.form.get("request_sent", "").strip() or item["request_sent"]

        if new_title != item["title"]:
            changes.append(f"Title: '{item['title']}' → '{new_title}'")
        if new_project != item["project"]:
            changes.append(f"Project: '{item['project']}' → '{new_project}'")
        if new_status != item["status"]:
            changes.append(f"Status: {item['status']} → {new_status}")
        if new_eta != (item["eta"] or ""):
            changes.append(f"ETA: '{item['eta']}' → '{new_eta}'")
        if new_deadline != (item["statutory_deadline"] or ""):
            changes.append(
                f"Statutory deadline: '{item['statutory_deadline']}' → '{new_deadline}'"
            )
        if new_contact != (item["contact_person"] or ""):
            changes.append(f"Contact: '{item['contact_person']}' → '{new_contact}'")
        if new_sent != (item["request_sent"] or ""):
            changes.append(f"Request sent: '{item['request_sent']}' → '{new_sent}'")

        body = request.form.get("details", item["details"]).strip()
        note = request.form.get("change_note", "").strip()
        if changes or note:
            summary = "; ".join(changes) if changes else "Notes updated"
            if note:
                summary = f"{summary} — {note}" if changes else note
            body = append_changelog(body, summary)

        new_data = {
            "id": item["id"],
            "title": new_title,
            "project": new_project,
            "contact_person": new_contact,
            "request_sent": new_sent,
            "last_updated": today(),
            "eta": new_eta,
            "statutory_deadline": new_deadline,
            "status": new_status,
            "details": body,
        }

        # If project changed, move both the .md file and any attachments folder.
        old_path = item["path"]
        new_path = DATA_DIR / slugify(new_project) / f"{item['id']}.md"
        if old_path != new_path:
            old_attach = old_path.parent / "_attachments" / item["id"]
            new_attach = new_path.parent / "_attachments" / item["id"]
            if old_attach.exists():
                new_attach.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(old_attach), str(new_attach))
            old_path.unlink(missing_ok=True)
        dump_file(new_path, new_data)
        flash("Request updated.", "success")
        return redirect(url_for("view_request", request_id=item["id"]))

    return render_template(
        "form.html",
        item=item,
        projects=list_projects(),
        statuses=STATUSES,
        mode="edit",
        default_statutory_days=DEFAULT_STATUTORY_DAYS,
    )


@app.route("/r/<request_id>/delete", methods=["POST"])
def delete_request(request_id: str):
    item = find_one(request_id)
    if not item:
        abort(404)
    # Remove attachments folder too (if any).
    folder = attachments_dir(item)
    if folder.exists():
        shutil.rmtree(folder, ignore_errors=True)
    item["path"].unlink(missing_ok=True)
    # Remove the project folder if it's now empty.
    try:
        item["path"].parent.rmdir()
    except OSError:
        pass
    flash(f"Deleted request '{item['title']}'.", "warning")
    return redirect(url_for("index"))


# ---------------------------------------------------------------------------
# Attachment routes
# ---------------------------------------------------------------------------


@app.route("/r/<request_id>/upload", methods=["POST"])
def upload_attachment(request_id: str):
    item = find_one(request_id)
    if not item:
        abort(404)

    files = request.files.getlist("files")
    if not files or all(not f.filename for f in files):
        flash("No files were selected.", "warning")
        return redirect(url_for("view_request", request_id=item["id"]))

    folder = attachments_dir(item)
    folder.mkdir(parents=True, exist_ok=True)

    saved = []
    for f in files:
        if not f.filename:
            continue
        name = safe_attachment_name(f.filename)

        # avoid clobber
        target = folder / name
        stem, _, ext = name.rpartition(".")
        i = 2
        while target.exists():
            base = stem if stem else name
            suffix = f".{ext}" if stem else ""
            target = folder / f"{base}-{i}{suffix}"
            i += 1

        f.save(target)
        saved.append(target.name)

    if saved:
        # log the upload to the markdown change log
        item = find_one(request_id)  # reread for current body
        body = append_changelog(
            item["details"],
            f"Attached file{'s' if len(saved) > 1 else ''}: {', '.join(saved)}",
        )
        new_data = {**item, "last_updated": today(), "details": body}
        dump_file(item["path"], new_data)
        flash(
            f"Uploaded {len(saved)} file{'s' if len(saved) > 1 else ''}: "
            + ", ".join(saved),
            "success",
        )
    return redirect(url_for("view_request", request_id=item["id"]))


@app.route("/r/<request_id>/files/<path:filename>")
def download_attachment(request_id: str, filename: str):
    item = find_one(request_id)
    if not item:
        abort(404)
    # Block traversal: filename must be the basename only.
    if "/" in filename or "\\" in filename or filename.startswith("."):
        abort(400)
    folder = attachments_dir(item)
    if not folder.exists():
        abort(404)
    return send_from_directory(folder, filename, as_attachment=True)


@app.route("/r/<request_id>/files/<filename>/delete", methods=["POST"])
def delete_attachment(request_id: str, filename: str):
    item = find_one(request_id)
    if not item:
        abort(404)
    if "/" in filename or "\\" in filename or filename.startswith("."):
        abort(400)
    folder = attachments_dir(item)
    target = folder / filename
    if not target.exists() or not target.is_file():
        abort(404)

    # Soft delete: move to _trash/ under the attachments folder.
    trash = folder / "_trash"
    trash.mkdir(exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    trashed = trash / f"{stamp}-{filename}"
    shutil.move(str(target), str(trashed))

    body = append_changelog(item["details"], f"Removed attachment: {filename}")
    new_data = {**item, "last_updated": today(), "details": body}
    dump_file(item["path"], new_data)
    flash(f"Moved '{filename}' to trash.", "warning")
    return redirect(url_for("view_request", request_id=item["id"]))


# ---------------------------------------------------------------------------
# Error handlers
# ---------------------------------------------------------------------------


@app.errorhandler(413)
def too_large(_e):
    flash(
        f"Upload too large — the per-request cap is {MAX_UPLOAD_MB} MB. "
        "Split the file or zip it first.",
        "error",
    )
    # Best-effort redirect back to wherever they came from.
    return redirect(request.referrer or url_for("index")), 302


@app.context_processor
def inject_globals():
    return {"app_title": "Project/Data Tracker"}


if __name__ == "__main__":
    # Port 5050 instead of 5000 — newer macOS versions reserve 5000 for
    # the AirPlay Receiver service. Override with: python3 app.py --port=N
    port = 5050
    print(f"\n  Project/Data Tracker running at http://localhost:{port}\n")
    app.run(debug=True, port=port)
