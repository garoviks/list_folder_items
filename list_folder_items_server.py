#!/usr/bin/env python3
"""Dual-pane folder listing server. Port 8200."""

import json
import os
import shutil
import signal
import subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs, quote

PORT = 8200
SRC_DIR = "/home/nesha/Downloads/comics_download/"
DEST_DIR = "/mnt/extramedia/Comics"
ALLOWED_ROOTS = [Path(SRC_DIR).resolve(), Path(DEST_DIR).resolve()]
HTML_FILE = Path(__file__).parent / "list_folder_items.html"


def is_allowed(path: Path) -> bool:
    resolved = path.resolve()
    return any(
        resolved == root or str(resolved).startswith(str(root) + os.sep)
        for root in ALLOWED_ROOTS
    )


def format_size(n: int) -> str:
    if n >= 1024 ** 2:
        return f"{n / 1024 ** 2:.1f} MiB"
    if n >= 1024:
        return f"{n / 1024:.1f} KiB"
    return f"{n} B"


def format_date(ts: float) -> str:
    import datetime
    dt = datetime.datetime.fromtimestamp(ts)
    return dt.strftime("%d/%m/%y %I:%M %p")


def list_dir(path_str: str) -> dict:
    path = Path(path_str)
    if not path.is_dir():
        raise ValueError("Not a directory")
    if not is_allowed(path):
        raise PermissionError("Path not allowed")

    items = []
    with os.scandir(path) as it:
        for entry in sorted(it, key=lambda e: e.name.lower()):
            stat = entry.stat(follow_symlinks=False)
            if entry.is_dir(follow_symlinks=False):
                try:
                    items_count = len(list(os.scandir(entry.path)))
                except PermissionError:
                    items_count = None
                items.append({
                    "name": entry.name,
                    "ext": "",
                    "is_dir": True,
                    "items_count": items_count,
                    "size_bytes": None,
                    "size": None,
                    "mtime": stat.st_mtime,
                    "modified": format_date(stat.st_mtime),
                })
            else:
                name_parts = entry.name.rsplit(".", 1)
                stem = name_parts[0] if len(name_parts) == 2 else entry.name
                ext = name_parts[1] if len(name_parts) == 2 else ""
                size_bytes = stat.st_size
                items.append({
                    "name": stem,
                    "ext": ext,
                    "is_dir": False,
                    "items_count": None,
                    "size_bytes": size_bytes,
                    "size": format_size(size_bytes),
                    "mtime": stat.st_mtime,
                    "modified": format_date(stat.st_mtime),
                })

    parent = str(path.parent) if path.parent != path else None
    return {"path": str(path), "parent": parent, "items": items}


def resolve_allowed_file(path_str: str) -> tuple[int, str, Path | None]:
    """Resolve a path and confirm it is a regular file inside the allowed roots.

    Order matters: containment is checked on the *resolved* path, before anything touches
    the filesystem, so a `..` chain or a symlink cannot walk out of ALLOWED_ROOTS.

    Returns (status, message, path). `path` is None unless status is 200. Both /api/open
    and /api/download go through here, so the two cannot drift apart.
    """
    try:
        resolved = Path(path_str).resolve()
    except (OSError, RuntimeError):  # RuntimeError: symlink loop
        return 400, "Cannot resolve path", None

    if not is_allowed(resolved):
        return 403, "Path not allowed", None

    try:
        if not resolved.exists():
            return 404, "File does not exist", None
        if not resolved.is_file():
            return 400, "Not a regular file", None
    except OSError:
        # exists()/is_file() raise PermissionError inside an unreadable directory;
        # they do not return False.
        return 403, "Cannot inspect path", None

    return 200, "", resolved


def content_disposition(name: str) -> str:
    """Attachment header that survives the quotes, brackets and accents in comic filenames.

    The plain `filename=` is a mangled ASCII fallback for old clients; `filename*=` carries
    the real UTF-8 name and is what every current browser actually uses.
    """
    ascii_name = name.encode("ascii", "replace").decode("ascii").replace('"', "_")
    return f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(name)}"


def open_file(path_str: str) -> tuple[int, str]:
    """Hand a file to the desktop's default application. Returns (status, message)."""
    code, message, resolved = resolve_allowed_file(path_str)
    if resolved is None:
        return code, message

    try:
        subprocess.Popen(
            ["xdg-open", str(resolved)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,  # survives this server being stopped
        )
    except FileNotFoundError:
        return 500, "xdg-open is not installed"
    except OSError as e:
        return 500, f"Could not launch: {e}"

    return 200, f"Opened {resolved.name}"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def send_json(self, code: int, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", len(body))
        self.end_headers()
        self.wfile.write(body)

    def send_file(self, path_str: str):
        """Stream a file to the client as an attachment."""
        code, message, resolved = resolve_allowed_file(path_str)
        if resolved is None:
            self.send_json(code, {"error": message})
            return

        try:
            size = resolved.stat().st_size
            handle = resolved.open("rb")
        except OSError as e:
            self.send_json(500, {"error": f"Could not read file: {e}"})
            return

        with handle:
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", size)
            self.send_header("Content-Disposition", content_disposition(resolved.name))
            self.end_headers()
            try:
                # Copied in chunks: comics run to hundreds of MB and must not be
                # read into memory in one piece.
                shutil.copyfileobj(handle, self.wfile, 64 * 1024)
            except (BrokenPipeError, ConnectionResetError):
                pass  # reader cancelled the download; headers are already sent

    def send_head_only(self, code: int, message: str):
        """Headers-only reply. A HEAD response must not carry a body, so the reason travels
        in a header instead of the usual JSON.

        The message is forced to ASCII with CR/LF stripped: one caller interpolates an
        OSError that can contain a filename, and a filename must not be able to inject a
        header.
        """
        safe = message.encode("ascii", "replace").decode("ascii")
        safe = safe.replace("\r", " ").replace("\n", " ")
        self.send_response(code)
        self.send_header("Content-Length", "0")
        self.send_header("X-Error", safe)
        self.end_headers()

    def do_HEAD(self):
        """Status-only probe for /api/download.

        The UI asks before it starts a download. A bare `<a download>` on a refused path
        saves the error JSON to disk as a tiny file, so the reader sees a completed
        download and a broken comic. This runs the same resolve_allowed_file() as the GET,
        so the probe cannot approve what the GET would refuse.
        """
        parsed = urlparse(self.path)
        if parsed.path != "/api/download":
            self.send_head_only(404, "Not found")
            return

        path_str = parse_qs(parsed.query).get("path", [None])[0]
        if not path_str:
            self.send_head_only(400, "path parameter required")
            return

        code, message, resolved = resolve_allowed_file(path_str)
        if resolved is None:
            self.send_head_only(code, message)
            return

        try:
            size = resolved.stat().st_size
        except OSError as e:
            self.send_head_only(500, f"Could not read file: {e}")
            return

        # The headers the GET would send, without the body.
        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Length", size)
        self.send_header("Content-Disposition", content_disposition(resolved.name))
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/":
            try:
                html = HTML_FILE.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", len(html))
                self.end_headers()
                self.wfile.write(html)
            except FileNotFoundError:
                self.send_json(404, {"error": "HTML file not found"})
        elif parsed.path == "/api/list":
            params = parse_qs(parsed.query)
            path_str = params.get("path", [None])[0]
            if not path_str:
                self.send_json(400, {"error": "path parameter required"})
                return
            try:
                result = list_dir(path_str)
                self.send_json(200, result)
            except PermissionError as e:
                self.send_json(403, {"error": str(e)})
            except (ValueError, OSError) as e:
                self.send_json(400, {"error": str(e)})
        elif parsed.path == "/api/download":
            path_str = parse_qs(parsed.query).get("path", [None])[0]
            if not path_str:
                self.send_json(400, {"error": "path parameter required"})
                return
            self.send_file(path_str)
        else:
            self.send_json(404, {"error": "Not found"})

    def do_POST(self):
        if urlparse(self.path).path != "/api/open":
            self.send_json(404, {"error": "Not found"})
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
            path_str = json.loads(self.rfile.read(length))["path"]
        except (ValueError, KeyError, TypeError):
            self.send_json(400, {"error": "JSON body with a 'path' key required"})
            return
        code, message = open_file(path_str)
        self.send_json(code, {"message": message} if code == 200 else {"error": message})


if __name__ == "__main__":
    # Launched viewers are never waited on, so let the kernel reap them instead of
    # accumulating one zombie process per opened file.
    signal.signal(signal.SIGCHLD, signal.SIG_IGN)

    # Bound to loopback, not every interface: /api/open launches programs, so exposing
    # this to the LAN would let anyone on the network run a viewer on this machine.
    #
    # Threading, because a download streams for as long as the file takes; a single-threaded
    # server would stop answering /api/list until it finished, freezing the UI mid-download.
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(f"List Folder Items — http://localhost:{PORT}")
    print(f"  Left:  {SRC_DIR}")
    print(f"  Right: {DEST_DIR}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
