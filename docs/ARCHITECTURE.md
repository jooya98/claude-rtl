# Architecture Overview — Claude Desktop RTL

This document details the architectural design, evolution, and security rationale of the Claude Desktop RTL support utility.

---

## 1. Background & Evolution

Claude Desktop is built as a packaged Electron application. Currently, it does not provide Right-to-Left (RTL) rendering support, causing Hebrew, Arabic, and Persian text to misalign and display incorrectly.

### The Legacy Proof of Concept (PoC) Daemon
The initial prototype attempted to enable RTL support by doing the following:
1. Running Claude Desktop with Chromium DevTools Protocol (CDP) enabled via `--remote-debugging-port=127.0.0.1:9333`.
2. Running a persistent background Python daemon that polled `http://127.0.0.1:9333/json` every two seconds.
3. Attaching WebSockets to running pages and injecting bidi JavaScript code using CDP's `Page.addScriptToEvaluateOnNewDocument`.
4. Registering a `systemd --user` service to keep the daemon alive, and overriding local `.desktop` launcher shortcuts with a wrapper script to enforce the debugging port flags.

### Why We Restructured the Architecture
We moved away from the legacy CDP daemon design for several major reasons:

| Feature / Metric | Legacy CDP Daemon Architecture | Modern Preload Injection Architecture (Current) |
| :--- | :--- | :--- |
| **Security Risk** | **Critical**. Leaves TCP port `9333` open, allowing any local script or malicious website to control the application. | **None**. No TCP ports are opened. Injection runs fully inside the Electron boundary. |
| **Overhead** | Persistent Python daemon process running in background polling every 2s. | **Zero**. Patch is applied once. Injection runs natively in the Electron renderer only when loaded. |
| **Reliability** | High fragility. Relies on WebSocket connection stability and process timing. | **Absolute**. Embedded directly inside the application's startup preload scripts. |
| **Portability** | Hard to port. Relies on systemd, bash wrappers, and customized desktop shortcuts. | **High**. The patcher is written in pure Python; easily runs on Linux, macOS, and Windows. |

---

## 2. Security Vulnerability of CDP (Chrome DevTools Protocol)
Leaving a CDP debugging port open on `127.0.0.1` represents a major security vulnerability for desktop applications, especially one like Claude:
* **Token & Data Theft**: Any local application (or browser tab executing JavaScript that exploits DNS rebinding or WebSocket vulnerabilities) could connect to port `9333` and inspect the memory, cookies, active conversations, and inputs.
* **Command Execution**: Because Claude Desktop has integration with the local filesystem and Model Context Protocol (MCP) servers, compromising the Claude process allows an attacker to execute arbitrary local commands on the user's behalf.
* **Malicious Script Injection**: An attacker could manipulate Claude Desktop into sending rogue prompts, stealing user-entered keys, or writing malicious files.

By eliminating CDP attachment, we close this attack surface entirely.

---

## 3. Modern Preload Injection Architecture
The current architecture injects the bidirectional layout handler directly into Claude Desktop's packaged application archive (`app.asar`).

```mermaid
graph TD
    A[claude-rtl Patcher] -- 1. Stream & Parse --> B(Original app.asar)
    A -- 2. Strip old injection if any --> C(Preload JS)
    A -- 3. Append RTL JS Payload --> C
    A -- 4. Write contiguous file stream --> D(Atomic temp.asar)
    D -- 5. Rename & Swap --> E(Patched app.asar)
    
    F[Claude Desktop Startup] --> G[Reads mainView.js / mainWindow.js]
    G --> H{Matches Origin?}
    H -- https://claude.ai --> I[Run RTL Observer]
    H -- other --> J[Skip]
```

### Streamed ASAR Rewriting
The Electron ASAR format is a custom tar-like archive consisting of:
1. A 4-byte Pickle header prefix.
2. An index JSON header describing all file offsets and sizes.
3. Padded binary payload block.

To patch the code, we implemented a custom, pure-Python streamed ASAR parser and writer (`asar.py`):
1. **Low Memory Footprint**: Instead of reading the entire archive into RAM, the parser reads the JSON header, locates the target files (`.vite/build/mainWindow.js` and `.vite/build/mainView.js`), modifies their contents, recalculates all file offsets and sizes, and streams the payloads directly from the old archive to the new archive in chunks.
2. **Atomic Safety**: The patcher writes the new ASAR to a temporary file (`.asar.tmp`) in the same directory as the target ASAR. Only when the write completes successfully does it call `os.replace` to replace the original file. This prevents corrupting the installation in case of system crashes or disk capacity issues.
3. **Permissions Preservation**: The patcher reads the file permissions (`st_mode`) of the original `app.asar` and applies them to the patched file, preventing startup issues due to read/write ownership problems.

---

## 4. Module Boundaries

The code is strictly decoupled to ensure maintainability:
* [asar.py](file:///home/juya/Hub/toolbox/apps/claude-rtl/src/claude_rtl/asar.py): A generic, reusable Electron ASAR utility. It handles reading the binary header, walking the file directory tree, recalculating index offsets, and performing streamed rewrites of one or more files in a single pass.
* [injector.py](file:///home/juya/Hub/toolbox/apps/claude-rtl/src/claude_rtl/injector.py): Implements domain-specific patching logic, resolves installation paths based on the host OS (Linux, macOS, Windows), defines the injected Javascript bidi logic, and performs legacy daemon cleanups.
* [cli.py](file:///home/juya/Hub/toolbox/apps/claude-rtl/src/claude_rtl/cli.py): A clean CLI wrapper mapping commands (`status`, `install`, `uninstall`, `diagnose`) to injector actions, providing transparent user feedback and advice.
