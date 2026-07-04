# Troubleshooting Guide — Claude Desktop RTL

This guide helps you resolve common issues encountered when using the Claude Desktop RTL patch utility.

---

## 1. "Permission Denied" Error

### The Problem
During `install` or `uninstall`, the tool displays:
```
Permission denied. Please run this command with administrative privileges (e.g. using 'sudo').
```

### The Solution
The system-wide Claude Desktop installation requires administrator rights to overwrite. 
* **Linux / macOS**: Prepend your command with `sudo`:
  ```bash
  sudo python3 bin/claude-rtl install
  ```
* **Windows**: Open the command prompt as **Administrator** before running the command.

---

## 2. "Claude Desktop installation not found" Error

### The Problem
The tool returns:
```
Claude Desktop installation not found (looked for /usr/lib/claude-desktop/resources/app.asar).
```

### The Solution
This means Claude is installed in a non-standard directory, or you are running an unsupported distribution format (e.g. Flatpak or Snap, which isolate application files).
1. Run the diagnostics tool to see what paths are resolved:
   ```bash
   python3 bin/claude-rtl diagnose
   ```
2. If Claude is installed at a custom path, you can set up a symlink or manually copy `/path/to/custom/app.asar` to `/usr/lib/claude-desktop/resources/app.asar` before running the patch.

---

## 3. RTL text is still not aligned after patching

### The Problem
The patch completed successfully and is reported as `Active` by the status command, but Hebrew/Arabic/Persian messages are still rendering Left-to-Left (LTR).

### The Solution
1. **Restart Claude Desktop**: Ensure that all Claude processes are completely terminated. Electron applications can remain active in the background tray.
   * On Linux:
     ```bash
     killall claude-desktop
     ```
   * Restart the application from your launcher.
2. **Unsupported Layout Containers**: The injected code excludes layout elements like code blocks, Monaco editors, and CodeMirror instances (`.cm-editor`) to prevent coding formatting bugs. Verify that the text you are testing is inside a normal chat paragraph, list item, or blockquote.

---

## 4. Recovering from an installation corruption

### The Problem
Claude Desktop crashes during startup, or refuses to open after applying the patch.

### The Solution
The tool is designed to fail safely using atomic renames, but if a third-party application or disk crash corrupts the `app.asar` file, you can restore the original backup manually:

#### Automated Restore
```bash
sudo python3 bin/claude-rtl uninstall
```

#### Manual Restore (Linux)
If the tool itself is inaccessible, run:
```bash
sudo cp /usr/lib/claude-desktop/resources/app.asar.bak /usr/lib/claude-desktop/resources/app.asar
```

#### Manual Restore (macOS)
```bash
sudo cp /Applications/Claude.app/Contents/Resources/app.asar.bak /Applications/Claude.app/Contents/Resources/app.asar
```

#### Manual Restore (Windows)
```cmd
copy "%LOCALAPPDATA%\Programs\claude-desktop\resources\app.asar.bak" "%LOCALAPPDATA%\Programs\claude-desktop\resources\app.asar"
```
Once restored, Claude Desktop will revert back to its clean factory-installed state.
