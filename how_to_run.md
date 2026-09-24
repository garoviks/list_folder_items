# List Folder Items — How to Run

## Prerequisites

- Python 3.8+
- Directories accessible:
  - `/home/nesha/Downloads/comics_download/`
  - `/mnt/extramedia/Comics/`

---

## Start the Server

### Normal use — the menu entry

Application menu → **Utility** → **List Folder Items**.

This runs `launch.sh`, which replaces any running instance, waits for the port to accept
connections, and opens the browser for you. Nothing to keep open, nothing to type.

The same thing from a terminal:

```bash
/home/nesha/scripts/list_folder_items/launch.sh
```

Launching it again restarts the server rather than opening a second tab — `launch.sh` kills the
previous instance first. That is deliberate, and matches the other comic tools.

### Manually, when you want to see the log

```bash
cd /home/nesha/scripts/list_folder_items
python3 list_folder_items_server.py
```

Output:
```
List Folder Items — http://localhost:8200
  Left:  /home/nesha/Downloads/comics_download/
  Right: /mnt/extramedia/Comics
```

Keep this terminal open. Press **Ctrl+C** to stop. Note the server itself logs nothing per request;
this only shows startup and crashes.

### Stopping it

```bash
pkill -f list_folder_items_server
```

---

## Open in Browser

```
http://localhost:8200
```

Both panes load immediately with the default folders. The menu entry opens this for you.

**`localhost` only.** The server binds `127.0.0.1`, so it is unreachable from other machines by
design — `POST /api/open` launches desktop applications, and a LAN-reachable port would let anything
on the network start programs here. To reach it from another machine, see the SSH section below.

---

## Browse from Another Machine (e.g. a Mac)

The server binds to `127.0.0.1` only, so it is not reachable over the network — deliberately, because
`POST /api/open` launches desktop applications and a LAN-reachable port would let any machine start
programs here (see FR6/FR7 in the requirements).

To reach it from another machine, forward the port over SSH rather than opening it to the LAN. Access
is then controlled by your SSH key, not by an IP address, and the traffic is encrypted.

**Server side: nothing to change.** `sshd` is already running on `media` (`192.168.68.58`). Just make
sure the app itself is started — menu entry **List Folder Items**, or `./launch.sh`.

### One-off

On the Mac:

```bash
ssh -N -L 8200:127.0.0.1:8200 nesha@192.168.68.58
```

Leave that running, and browse to `http://localhost:8200` **on the Mac**. The `-N` means "forward
ports, don't open a shell". Stop with Ctrl+C.

### Permanent

Add to `~/.ssh/config` **on the Mac**:

```
Host media
    HostName 192.168.68.58
    User nesha
    LocalForward 8200 127.0.0.1:8200
    ServerAliveInterval 30
    ServerAliveCountMax 3
```

Then the tunnel is just `ssh -N media`. The `ServerAlive*` lines drop the tunnel promptly when the
network goes away, instead of leaving it wedged.

If you are still typing a password, set up key auth once:

```bash
ssh-keygen -t ed25519        # only if you do not already have a key
ssh-copy-id nesha@192.168.68.58
```

### Always on (optional)

`~/Library/LaunchAgents/com.nesha.listfolderitems.tunnel.plist` on the Mac:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>        <string>com.nesha.listfolderitems.tunnel</string>
    <key>ProgramArguments</key>
    <array>
        <string>/usr/bin/ssh</string>
        <string>-N</string>
        <string>media</string>
    </array>
    <key>RunAtLoad</key>    <true/>
    <key>KeepAlive</key>    <true/>
</dict>
</plist>
```

Load it with `launchctl load ~/Library/LaunchAgents/com.nesha.listfolderitems.tunnel.plist`.
`KeepAlive` restarts the tunnel if it drops. This requires key auth — it cannot type a password.

### Getting a comic onto the Mac

Hover the file row and press **D**. It downloads through the tunnel into the Mac's normal
Downloads folder, under its real filename. Open it there with any Mac comic reader.

That is the remote counterpart to double-click: **double-click opens on the server, D downloads to
you.** Folders ignore the key.

The shortcut is off while the cursor is in a filter box, so you can type "d" in a search term
without triggering a 400 MB download.

For scripted or bulk copies, `scp` is still the better tool:

```bash
scp nesha@192.168.68.58:"/mnt/extramedia/Comics/Some Comic (2026).cbz" ~/Downloads/
```

### Things that will confuse you

- **Double-click opens the file on the media server's screen, not on the Mac.** `xdg-open` runs
  server-side. Browsing, sorting, filtering and navigating all behave normally; opening is remote.
  Use **D** to download instead.
- **Use `http://localhost:8200` on the Mac, not `http://192.168.68.58:8200`.** The second will be
  refused — that is the loopback binding working correctly, not a fault.
- **If port 8200 is already taken on the Mac**, forward to a different local port:
  `ssh -N -L 8300:127.0.0.1:8200 nesha@192.168.68.58`, then browse `http://localhost:8300`.
- **The tunnel does not start the app.** If the page does not load, check the server is running on
  `media` first.

---

## File Structure

```
/home/nesha/scripts/list_folder_items/
├── list_folder_items_server.py     (HTTP server, port 8200)
├── list_folder_items.html          (web UI, single file)
├── launch.sh                       (start + open browser; used by the menu entry)
├── how_to_run.md                   (this file)
├── LIST_FOLDER_ITEMS_ARCHITECTURE.md
├── LIST_FOLDER_ITEMS_REQUIREMENTS.md
├── LIST_FOLDER_ITEMS_USER_GUIDE.md
└── eval/                           (local-LLM benchmarking; unrelated to the app, gitignored)
```

The menu entry lives at `~/.local/share/applications/list-folder-items.desktop` and points at
`launch.sh`.

---

## No Dependencies

Standard library only. No `pip install` needed.
