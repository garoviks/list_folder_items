# List Folder Items — Requirements

**Current version: v1.3**

## Overview

List Folder Items is a dual-pane folder browser web app. It displays the contents of two directories side by side, with navigation, sorting, and filtering. View-only — no file operations.

| Item | Value |
|------|-------|
| Default left folder | `/home/nesha/Downloads/comics_download/` |
| Default right folder | `/mnt/extramedia/Comics/` |
| Server | `http://localhost:8200` |

---

## Functional Requirements

### FR1: Dual-Pane Display

- Two panes displayed side by side, equal width
- Each pane independently shows the contents of one directory
- Default paths loaded on startup without user input

### FR2: Directory Listing

- List direct children only (top-level, no recursion)
- Show both files and folders mixed in the same list
- For each item display:

| Column | Files | Folders |
|--------|-------|---------|
| Name | filename without extension | folder name |
| Ext | file extension | *(empty)* |
| Items | *(empty)* | count of direct children |
| Size | human-readable (MiB/KiB/B) | *(empty)* |
| Modified | date and time | date and time |

- `..` entry pinned at top of each pane (when not at root) for parent navigation
- Inaccessible subdirectory item count shown as `?`

### FR3: Navigation

- **Double-click** a folder or `..` to navigate into it
- **Double-click** a file to open it in the system's default application (see FR7)
- Each pane maintains independent navigation history
- **◀ Back** button: return to previous directory in that pane
- **▶ Forward** button: go forward after going back
- Back/Forward buttons disabled when history is empty
- Current path displayed in toolbar above each pane

### FR4: Sorting

- Click any column header to sort by that column
- First click: ascending (↑); second click on same column: descending (↓)
- Sort indicator shown in active column header
- Sort persists within a pane until changed
- Sort keys: Name/Ext → alphabetic; Items/Size → numeric; Modified → chronological
- `..` row always stays pinned at top regardless of sort

### FR5: Filtering

- Filter input at the bottom of each pane
- Case-insensitive substring match on the Name column
- Applied instantly as the user types (no button needed)
- Filter cleared automatically when navigating to a new folder

### FR6: Security

- Server only serves paths within the two allowed roots
- Requests outside allowed roots return HTTP 403
- Server binds to `127.0.0.1` only, never `0.0.0.0`. FR7 launches desktop applications, so a
  LAN-reachable port would let any machine on the network start programs here. The consequence
  is accepted deliberately: the app is usable only from the machine it runs on.

### FR7: Opening Files

Added in v1.2. This was out of scope for v1.0 — it is the first thing the app does that has an
effect outside the browser, so it is specified rather than assumed.

- `POST /api/open` with a JSON body `{"path": "..."}` hands the file to the desktop's default
  application via `xdg-open`
- The path is fully resolved (symlinks followed) **before** the containment check, so `..` chains
  and symlinks cannot leave the allowed roots
- The launcher is invoked with an argument **list**, never a shell string — a filename may
  legitimately contain shell metacharacters
- Responses: `200` launched · `400` not a regular file, or unresolvable path · `403` outside the
  allowed roots, or the path cannot be inspected · `404` does not exist · `500` the launcher
  itself failed
- A failed launch returns `500`, never `403` — "the viewer is missing" and "you may not read this"
  are different answers and must not be merged
- The viewer is started detached and is not waited on; it outlives the server

### FR8: Downloading Files

Added in v1.3, for browsing from another machine over an SSH tunnel. `xdg-open` runs on the
server, so double-click opens a comic on the *server's* screen — useless from a remote browser.
Downloading is the remote equivalent.

- `GET /api/download?path=...` streams the file as an attachment
- Hovering a file row and pressing **D** downloads it. Folders ignore the key
- Containment is checked by the same routine as FR7 (`resolve_allowed_file`), so the two
  endpoints cannot drift apart. Same status codes: `400` `403` `404`
- The file is streamed in 64 KiB chunks, never read into memory whole — comics reach 500 MB
- `Content-Disposition` carries both a mangled ASCII `filename=` and an RFC 5987 `filename*=`
  with the real UTF-8 name; comic filenames routinely contain quotes, brackets and accents
- A reader cancelling mid-download is normal, not an error: the resulting broken pipe is
  swallowed rather than logged
- The UI probes with `HEAD` on the same URL before starting the download, and reports a refusal
  rather than starting it. Without the probe a refused path is saved to disk as a few bytes of
  error JSON — the reader gets a finished download and a broken comic. `HEAD` goes through the
  same `resolve_allowed_file`, so it cannot approve what the `GET` would refuse
- The refusal reason travels in an `X-Error` header, forced to ASCII with CR/LF stripped: a
  `HEAD` response carries no body, and a filename must not be able to inject a header
- The server is threaded. A single-threaded server would stop answering `/api/list` for the
  duration of a download, freezing the UI

---

## Non-Functional Requirements

### Performance
- Directory listing response should feel instant for directories up to ~10,000 items
- Item count for subdirectories fetched via `os.scandir` — no recursion

### Usability
- Dark theme consistent with cp_downloads2comics
- Monospace font for numeric columns (size, items, modified)
- Hover highlight on rows

### Simplicity
- No external dependencies — Python stdlib only
- Single HTML file, single Python server file

---

## Out of Scope (v1.0)

- File copy, move, delete, or rename (download in FR8 is read-only and does not count)
- Recursive folder scanning
- Bookmarks or saved paths
- Multi-tab or multi-window
- Search across subdirectories
- Drag and drop

---

## Constraints

- **Python 3.10+** — standard library only. The server uses PEP 604 (`Path | None`) and PEP 585
  (`tuple[int, str]`) annotations, which are evaluated at import time. Running on 3.11 here.
- **Local filesystem** — mounted paths only
- **Browser**: Modern ES6 (Chrome, Firefox, Edge)

---

**Version**: v1.3
**Last Updated**: 2026-09-23
