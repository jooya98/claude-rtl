# Handoff: Claude Desktop RTL injector — debug port not opening

## Overall Goal

Claude Desktop (the Electron application installed from the official `.deb` package on Ubuntu 24.04 / nova) renders in LTR by default, which causes issues when displaying Persian/RTL text mixed with Latin terms.

Since Electron does not support browser extensions (such as the Firefox `rtl-helper` extension that the user has successfully used in Firefox), the chosen solution is a Python daemon that connects directly to Electron renderers through the **Chrome DevTools Protocol (CDP)** and injects per-paragraph RTL/LTR logic.

The injected logic is essentially the same approach used by RTL browser extensions: Persian paragraphs become RTL, while code blocks and purely Latin text remain LTR.

This architecture had apparently been attempted by the Anthropic team before (see the similar GitHub issue), but they abandoned it because they stated they "couldn't connect to CDP." Our goal has been to make that approach work properly.

---

## Important Technical Constraint

Claude Desktop uses `app.requestSingleInstanceLock()` (confirmed by grepping the extracted `app.asar`).

That means the `--remote-debugging-port` flag only has an effect when it is passed to the **very first** process instance.

Any subsequent launch simply forwards the request to the existing process (bringing its window into focus), so the debugging port is never opened.

---

## What Has Already Been Built and Tested

System:

- nova
- Ubuntu 24.04
- Wayland
- `systemd --user`
- default shell: fish

Actual executable:

```
/usr/lib/claude-desktop/claude-desktop
```

This is the real Electron ELF binary (not a shell wrapper).

`/usr/bin/claude-desktop` is merely a symlink.

---

### 1. RTL injector daemon

Location:

```
/home/juya/Hub/toolbox/apps/claude-rtl/inject.py
```

Behavior:

- Polls `http://127.0.0.1:9333/json` every two seconds using `urllib`.
- Retrieves the list of CDP targets (renderer windows).
- For every new target of type `page`, connects to its
  `webSocketDebuggerUrl` using the `websocket-client` library.

`websocket-client` was installed via:

```bash
pip3 install --break-system-packages --user \
  --index-url https://pypi.org/simple websocket-client
```

The explicit `--index-url` was required because the system's default pip mirror (`mirror.iranserver.com`) did not contain the package.

After connecting, the daemon sends the following CDP commands:

- `Page.enable`
- `Runtime.enable`
- `Page.addScriptToEvaluateOnNewDocument`
- `Runtime.evaluate`

The injected JavaScript:

- Determines paragraph direction using the first strong character (Hebrew/Arabic/Persian Unicode ranges vs `A-Za-z`) via regex.
- Sets:
  - `dir`
  - `unicode-bidi: plaintext`
  - appropriate `text-align`
- Applies this to:
  - `p`
  - `li`
  - `h1`–`h6`
  - `td`
  - `th`
  - `blockquote`
  - `div`
- Explicitly ignores:
  - `pre`
  - `code`
  - `kbd`
  - `samp`
  - `.cm-editor`
  - `.monaco-editor`

It also installs:

- a `MutationObserver` on `document.body` (including `characterData`) for streamed content
- a `setInterval()` every three seconds as a fallback

Each WebSocket remains permanently open.

A dedicated thread continuously calls `recv()` and discards incoming messages, because closing the socket causes Chromium to discard the previously registered `addScriptToEvaluateOnNewDocument` script.

---

### 2. Launcher wrapper

Location:

```
/home/juya/Hub/toolbox/apps/claude-rtl/launch-wrapper.sh
```

```bash
#!/usr/bin/env bash

REAL_BIN=/usr/lib/claude-desktop/claude-desktop

if pgrep -f "^$REAL_BIN\$" >/dev/null 2>&1; then
    exec "$REAL_BIN" "$@"
else
    exec "$REAL_BIN" --remote-debugging-port=127.0.0.1:9333 "$@"
fi
```

Both files have been made executable with `chmod +x`.

---

### 3. User systemd service (enabled and running)

Location:

```
/home/juya/.config/systemd/user/claude-rtl.service
```

```ini
[Unit]
Description=Claude Desktop RTL injector (CDP-based bidi fix)
After=graphical-session.target

[Service]
Type=simple
ExecStart=/usr/bin/python3 %h/Hub/toolbox/apps/claude-rtl/inject.py
Restart=on-failure
RestartSec=3

[Install]
WantedBy=default.target
```

Enabled with:

```bash
systemctl --user enable --now claude-rtl.service
```

The service is running successfully.

Logs confirm:

```
claude-rtl: watching for Claude Desktop debug targets...
```

It is simply waiting for port **9333** to become available.

---

### 4. Desktop launcher override

Location:

```
/home/juya/.local/share/applications/claude-desktop.desktop
```

This is a copy of:

```
/usr/share/applications/claude-desktop.desktop
```

with only the `Exec=` line changed to point to the wrapper.

`update-desktop-database` has already been run.

---

# Current Problem (This Is Where We Are Stuck)

The user completely exited Claude Desktop.

Running:

```bash
pgrep -a claude-desktop
```

returned nothing, confirming that no Claude Desktop processes were still alive.

The user then launched:

```bash
/home/juya/Hub/toolbox/apps/claude-rtl/launch-wrapper.sh
```

The shell prompt returned **immediately**, with no visible error.

Since the wrapper uses `exec`, the shell should have remained blocked until the application exited.

Returning immediately strongly suggests one of the following:

- the Electron binary never actually started,
- it crashed immediately,
- or the wrapper incorrectly matched

```bash
pgrep -f "^$REAL_BIN\$"
```

causing it to skip the `else` branch entirely, meaning the debugging flag was never passed.

---

# Last Requested Diagnostics (Still Waiting for User Response)

1. Run:

```bash
pgrep -a claude-desktop
```

immediately after launching the wrapper, to verify whether the process actually starts.

2. If it does not start, bypass the wrapper entirely and launch directly:

```bash
/ usr/lib/claude-desktop/claude-desktop \
    --remote-debugging-port=127.0.0.1:9333
```

(without `exec` or backgrounding)

and inspect any raw error output.

Possible issues include:

- missing `DISPLAY`
- missing `WAYLAND_DISPLAY`
- Electron rejecting the flag
- interaction with the previously observed renderer argument `--enable-sandbox`

---

# Remaining Hypotheses for the Next Agent

- The wrapper's

```bash
pgrep -f "^$REAL_BIN\$"
```

pattern may not behave as intended.

Using something like

```bash
pgrep -x claude-desktop
```

or another more robust process check may be preferable.

- When launched from a terminal (instead of a graphical session manager), Electron may lack access to `WAYLAND_DISPLAY` or `DISPLAY`.

Verify:

```bash
echo $WAYLAND_DISPLAY $DISPLAY
```

- The sandbox might somehow interfere with opening the local TCP debugging port (unlikely, but worth testing by temporarily adding `--no-sandbox`).

- Once startup is fixed, verify that CDP is actually available:

```bash
curl -s http://127.0.0.1:9333/json | head -c 300
```

and simultaneously monitor:

```bash
journalctl --user -u claude-rtl -f
```

The service should eventually log something like:

```
claude-rtl: attached to ...
```

Finally, send a Persian message containing embedded Latin terminology and verify that paragraph direction is correctly applied.

---

# Access

The next agent can work directly on this machine using Desktop Commander (or any other tool with terminal access to **nova**).

The user (**juya**) is also sitting at the **nova** terminal and can execute any commands that need to be copied and pasted.
