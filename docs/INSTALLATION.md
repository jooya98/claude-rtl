# Installation Guide — Claude Desktop RTL

This guide walks you through installing and using the Claude Desktop Right-to-Left (RTL) patch utility on different platforms.

---

## Prerequisites

* **Python 3.7 or newer**: Ensure python is installed and available in your environment path.
* **Claude Desktop**: The official application should be installed.

---

## 1. Linux Installation (Ubuntu/Ubuntu-based Distributions)

This tool supports Ubuntu and Linux-first distributions.

### Step 1: Clone the Repository
```bash
git clone https://github.com/jooya98/claude-rtl.git
cd claude-rtl
```

### Step 2: Install in Editable/Local Mode (Optional)
If you wish to install the command system-wide or inside a Python virtual environment:
```bash
pip install -e .
```
This registers the global command `claude-rtl` on your shell.

### Step 3: Run the Patcher
Since the default Claude Desktop package is installed in `/usr/lib/claude-desktop/`, modifying it requires root privileges:
```bash
sudo python3 bin/claude-rtl install
```
*(Alternatively, if you installed via pip: `sudo claude-rtl install`)*

### Step 4: Restart Claude Desktop
Completely close and reopen Claude Desktop to load the patched files.

---

## 2. macOS Installation

### Step 1: Clone the Repository
```bash
git clone https://github.com/jooya98/claude-rtl.git
cd claude-rtl
```

### Step 2: Run the Patcher
On macOS, Claude Desktop is typically installed in `/Applications/Claude.app`. If your user has write access to the Applications folder, you can run:
```bash
python3 bin/claude-rtl install
```
If you encounter permission errors, prepend `sudo`:
```bash
sudo python3 bin/claude-rtl install
```

### Step 3: Restart the App
Relaunch Claude to apply the RTL fixes.

---

## 3. Windows Installation

### Step 1: Clone or Download the Repository
Clone the repository using Git, or download the ZIP archive from GitHub and extract it to a folder.

### Step 2: Run the Command Prompt as Administrator
1. Search for `cmd` or `Command Prompt` in the Windows Start Menu.
2. Right-click on it and choose **Run as Administrator**.
3. Navigate to the extracted `claude-rtl` directory:
   ```cmd
   cd C:\path\to\claude-rtl
   ```

### Step 3: Run the Patcher
```cmd
python bin\claude-rtl install
```
On Windows, this targets the installation folder located at `%LOCALAPPDATA%\Programs\claude-desktop\resources\app.asar`.

---

## 4. Re-applying the Patch After Claude Desktop Updates

When Claude Desktop receives an update from the package manager, it replaces the entire `app.asar` file, which removes our patch.

To restore RTL support, simply navigate back to the `claude-rtl` directory and run the install command again:
```bash
sudo python3 bin/claude-rtl install
```
The patcher will automatically detect the new version, create a new backup, and re-inject the bidi formatting script.
