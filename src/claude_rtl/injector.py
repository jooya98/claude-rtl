"""
injector.py - RTL injection logic, JS payloads, OS paths, and legacy cleanup.
"""

import os
import sys
import pwd
import shutil
import tempfile
from .asar import modify_files_in_asar, read_header, AsarError

# Target files inside the ASAR archive to inject our preload patch
TARGET_PRELOAD_PATHS = [
    ".vite/build/mainWindow.js",
    ".vite/build/mainView.js"
]

# Unique marker comments to identify and cleanly remove our injection
MARKER_START = "\n/* --- CLAUDE-RTL START --- */\n"
MARKER_END = "\n/* --- CLAUDE-RTL END --- */\n"


# The Javascript code injected into the preload script
RTL_JS_PAYLOAD = """;(function() {
  const isClaudePage = (function() {
    try {
      const origin = window.location.origin;
      return origin === 'https://claude.ai' || 
             origin === 'https://preview.claude.ai' || 
             origin === 'https://claude.com' || 
             origin === 'https://preview.claude.com' ||
             window.location.hostname === 'localhost' ||
             origin.endsWith('.ant.dev');
    } catch (e) {
      return false;
    }
  })();

  if (!isClaudePage) return;

  function initRTL() {
    if (window.__claudeRtlInstalled) return;
    window.__claudeRtlInstalled = true;

    console.log('[claude-rtl] Initializing Right-to-Left (RTL) support...');

    // 1. Inject styling rules for exact browser layout alignments
    try {
      const style = document.createElement('style');
      style.id = 'claude-rtl-styles';
      style.textContent = `
        @import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:ital,wght@0,100..800;1,100..800&family=Vazirmatn:wght@100..900&display=swap');

        /* Main font declarations for mixed Persian/English text rendering */
        body, 
        .font-claude-message, 
        .font-claude-response-body, 
        .standard-markdown, 
        p, li, h1, h2, h3, h4, h5, h6, blockquote, td, th, 
        .ProseMirror,
        textarea {
          font-family: 'JetBrains Mono', 'IRANSansXVF', 'IRANSansX', 'Vazirmatn', system-ui, -apple-system, BlinkMacSystemFont, sans-serif !important;
        }

        /* Align flipped text to the correct edge. */
        [data-rtl-dir="rtl"],
        [data-rtl-input][dir="rtl"] {
          text-align: right !important;
        }
        [data-rtl-dir="ltr"],
        [data-rtl-input][dir="ltr"] {
          text-align: left !important;
        }

        /* Lists: alignment and margins for bullet/number indicators. */
        ul[data-rtl-dir="rtl"],
        ol[data-rtl-dir="rtl"] {
          padding-right: 1.5em !important;
          padding-left: 0 !important;
        }

        /* Code Block Isolation */
        [data-rtl-dir="rtl"] code,
        [data-rtl-dir="rtl"] kbd,
        [data-rtl-dir="rtl"] samp,
        [data-rtl-dir="rtl"] pre {
          direction: ltr !important;
          unicode-bidi: isolate !important;
          text-align: left !important;
        }

        /* Math Formula Isolation */
        [data-rtl-dir="rtl"] .katex,
        [data-rtl-dir="rtl"] .katex-display,
        [data-rtl-dir="rtl"] .katex-mathml,
        [data-rtl-dir="rtl"] math {
          direction: ltr !important;
          unicode-bidi: isolate !important;
        }
        [data-rtl-dir="rtl"] .katex-display {
          text-align: center !important;
        }

        /* Zero-JS contenteditable & editor bidi alignment */
        .ProseMirror p, .ProseMirror div, [contenteditable="true"] p, [contenteditable="true"] div {
          unicode-bidi: plaintext !important;
          text-align: start !important;
        }
      `;
      document.documentElement.appendChild(style);
    } catch (e) {
      console.error('[claude-rtl] Failed to inject stylesheets:', e);
    }

    // 2. RTL detection script ranges (Hebrew, Arabic, Persian, etc.)
    const RTL_REG = /[\\u0590-\\u07FF\\uFB1D-\\uFDFD\\uFE70-\\uFEFC]/;

    function detectDir(text) {
      return text && RTL_REG.test(text) ? "rtl" : null;
    }

    // 3. Selectors & DOM hooks matching Claude's markup structure
    const RESPONSE_ROOTS = ".font-claude-message, .font-claude-response-body, .standard-markdown";
    const USER_MESSAGE = ".whitespace-pre-wrap.break-words";
    const MESSAGE_SCOPE = RESPONSE_ROOTS + ", " + USER_MESSAGE;

    // Block elements inside messages whose direction we set individually for correct margin/alignment
    const BLOCK_TAGS = "p, li, ul, ol, h1, h2, h3, h4, h5, h6, blockquote, dd, dt, td, th, summary, figcaption, div";
    const PROCESS_SELECTOR = MESSAGE_SCOPE + ", " + BLOCK_TAGS;

    // Never modify/set direction on these elements (let them remain LTR or handle separately)
    const SKIP_SELECTOR = "pre, code, .katex, .katex-display, [contenteditable], textarea, input, [data-rtl-skip]";
    const EDITABLE_SELECTOR = '[contenteditable="true"], textarea';

    const CONTENT_MARK = "data-rtl-dir";
    const INPUT_MARK = "data-rtl-input";

    function applyContentDir(el) {
      if (!el || el.nodeType !== 1) return;

      const prev = el.getAttribute(CONTENT_MARK);
      if (prev === null) {
        // Initial filter checks
        if (el.closest(SKIP_SELECTOR)) return;
        if (!el.closest(MESSAGE_SCOPE)) return;
      }

      // Read text content and determine direction
      const text = el.textContent || '';
      const dir = detectDir(text);
      
      if (!dir) {
        if (prev !== null) {
          el.removeAttribute("dir");
          el.removeAttribute(CONTENT_MARK);
        }
        return;
      }
      if (prev === dir) return;

      el.setAttribute("dir", dir);
      el.setAttribute(CONTENT_MARK, dir);
    }

    function applyEditorDir(el) {
      if (!el || el.nodeType !== 1) return;
      const text = "value" in el && typeof el.value === "string" ? el.value : el.textContent;
      const dir = detectDir(text) || (text && text.trim() ? "ltr" : null);
      if (!dir) return;
      if (el.getAttribute("dir") !== dir) el.setAttribute("dir", dir);
      if (!el.hasAttribute(INPUT_MARK)) el.setAttribute(INPUT_MARK, "1");
    }

    function eachMatch(root, selector, fn) {
      if (!root || root.nodeType !== 1) return;
      if (root.matches(selector)) fn(root);
      const nodes = root.querySelectorAll(selector);
      for (let i = 0; i < nodes.length; i++) fn(nodes[i]);
    }

    function processTree(root) {
      eachMatch(root, PROCESS_SELECTOR, applyContentDir);
    }

    function processEditors(root) {
      eachMatch(root, EDITABLE_SELECTOR, applyEditorDir);
    }

    // ---- Batched processing ------------------------------------------------
    // Coalesce mutations into requestAnimationFrame frames to prevent layout thrashing and loops.
    let pendingTrees = new Set();
    let pendingBlocks = new Set();
    let frameRequested = false;

    function requestFlush() {
      if (frameRequested) return;
      frameRequested = true;
      requestAnimationFrame(flush);
    }

    function flush() {
      frameRequested = false;
      const trees = pendingTrees;
      const blocks = pendingBlocks;
      pendingTrees = new Set();
      pendingBlocks = new Set();

      trees.forEach((node) => {
        processTree(node);
        processEditors(node);
      });
      blocks.forEach(applyContentDir);
    }

    // ---- MutationObserver --------------------------------------------------
    const observer = new MutationObserver((mutations) => {
      let scheduled = false;
      for (const m of mutations) {
        if (m.type === "childList") {
          for (const node of m.addedNodes) {
            if (node.nodeType === 1) {
              pendingTrees.add(node);
              scheduled = true;
            } else if (node.nodeType === 3 && node.parentElement) {
              const block = node.parentElement.closest(PROCESS_SELECTOR);
              if (block) {
                pendingBlocks.add(block);
                scheduled = true;
              }
            }
          }
        } else if (m.type === "characterData") {
          const parent = m.target.parentElement;
          const block = parent && parent.closest(PROCESS_SELECTOR);
          if (block) {
            pendingBlocks.add(block);
            scheduled = true;
          }
        }
      }
      if (scheduled) requestFlush();
    });

    // Handle composer dynamically as user types
    function onInput(e) {
      const t = e.target;
      if (!t || !t.closest) return;
      const editor = t.matches(EDITABLE_SELECTOR) ? t : t.closest(EDITABLE_SELECTOR);
      if (editor) applyEditorDir(editor);
    }

    const root = document.body || document.documentElement;
    observer.observe(document.documentElement, {
      childList: true,
      subtree: true,
      characterData: true,
    });
    document.addEventListener("input", onInput, true);

    processTree(root);
    processEditors(root);

    console.log('[claude-rtl] RTL support initialized successfully.');
  }

  if (document.readyState === 'loading') {
    window.addEventListener('DOMContentLoaded', initRTL);
  } else {
    initRTL();
  }
})();"""

def get_real_user():
    """
    Returns the username and home directory of the actual user who ran the script
    (even if running with sudo).
    """
    sudo_user = os.environ.get('SUDO_USER')
    if sudo_user:
        try:
            pw = pwd.getpwnam(sudo_user)
            return sudo_user, pw.pw_dir
        except KeyError:
            pass
            
    # Fallback to current process user
    username = os.environ.get('USER') or os.environ.get('LOGNAME') or 'unknown'
    home = os.path.expanduser('~')
    return username, home

def get_asar_paths():
    """
    Resolves standard installation paths for Claude Desktop's app.asar on various platforms.
    
    Returns:
        tuple: (asar_path, backup_path) or (None, None) if unsupported OS
    """
    system = sys.platform
    
    if system.startswith('linux'):
        # 1. Resolve relative to executable in PATH if exists
        claude_bin = shutil.which('claude-desktop')
        if claude_bin:
            try:
                real_bin = os.path.realpath(claude_bin)
                asar = os.path.join(os.path.dirname(real_bin), 'resources', 'app.asar')
                if os.path.exists(asar):
                    return asar, asar + ".bak"
            except Exception:
                pass
                
        # 2. Fall back to standard Ubuntu paths
        paths = [
            "/usr/lib/claude-desktop/resources/app.asar",
            "/usr/share/claude-desktop/resources/app.asar",
            "/opt/claude-desktop/resources/app.asar"
        ]
        for path in paths:
            if os.path.exists(path):
                return path, path + ".bak"
                
        # Return default expected path
        return paths[0], paths[0] + ".bak"
        
    elif system == 'darwin':
        path = "/Applications/Claude.app/Contents/Resources/app.asar"
        return path, path + ".bak"
        
    elif system == 'win32':
        local_app_data = os.environ.get('LOCALAPPDATA', '')
        if local_app_data:
            path = os.path.join(local_app_data, 'Programs', 'claude-desktop', 'resources', 'app.asar')
            return path, path + ".bak"
            
    return None, None

def check_status():
    """
    Checks the status of the RTL patch on the system.
    
    Returns:
        dict: Status information dictionary.
    """
    asar_path, backup_path = get_asar_paths()
    status = {
        "installed": False,
        "backup_exists": False,
        "asar_exists": False,
        "asar_path": asar_path,
        "backup_path": backup_path,
        "legacy_active": False,
        "write_permission": False
    }
    
    if not asar_path:
        return status
        
    status["asar_exists"] = os.path.exists(asar_path)
    status["backup_exists"] = os.path.exists(backup_path)
    
    # Check write permission
    if status["asar_exists"]:
        status["write_permission"] = os.access(asar_path, os.W_OK)
    else:
        # Check parent dir
        parent = os.path.dirname(asar_path)
        if os.path.exists(parent):
            status["write_permission"] = os.access(parent, os.W_OK)
            
    # Check if patch is installed in the ASAR
    if status["asar_exists"]:
        try:
            with open(asar_path, 'rb') as f:
                header, payload_start = read_header(f)
                files = {}
                # Simple function to collect target nodes
                def check_file(node, current_path):
                    if 'files' in node:
                        for k, v in node['files'].items():
                            check_file(v, current_path + [k])
                    else:
                        path_str = '/'.join(current_path)
                        if path_str in TARGET_PRELOAD_PATHS:
                            files[path_str] = node
                check_file(header, [])
                
                installed_statuses = []
                for target_path in TARGET_PRELOAD_PATHS:
                    if target_path in files:
                        node = files[target_path]
                        f.seek(payload_start + int(node['offset']))
                        content = f.read(node['size'])
                        installed_statuses.append(MARKER_START.encode('utf-8') in content)
                    else:
                        installed_statuses.append(False)
                
                # Consider installed if all target files contain the marker
                status["installed"] = all(installed_statuses)
        except Exception:
            pass
            
    # Check legacy CDP service status
    username, home = get_real_user()
    service_path = os.path.join(home, ".config", "systemd", "user", "claude-rtl.service")
    if os.path.exists(service_path):
        status["legacy_active"] = True
        
    return status

def clean_legacy_components():
    """
    Cleans up old systemd services, launcher wrappers, and desktop file modifications
    from the prototype version to prevent background running and clutter.
    
    Returns:
        list: Description of cleanup actions taken.
    """
    actions = []
    username, home = get_real_user()
    
    # 1. systemd user service cleanup
    service_path = os.path.join(home, ".config", "systemd", "user", "claude-rtl.service")
    if os.path.exists(service_path):
        actions.append("Found legacy systemd user service 'claude-rtl.service'.")
        # Run systemctl commands as the real user using sudo -u if currently root
        is_root = os.getuid() == 0
        cmd_prefix = f"sudo -u {username} " if is_root and username != 'root' else ""
        
        # Stop and disable service
        os.system(f"{cmd_prefix}systemctl --user stop claude-rtl.service >/dev/null 2>&1")
        os.system(f"{cmd_prefix}systemctl --user disable claude-rtl.service >/dev/null 2>&1")
        
        try:
            os.remove(service_path)
            actions.append(f"Successfully removed legacy service file: {service_path}")
            os.system(f"{cmd_prefix}systemctl --user daemon-reload >/dev/null 2>&1")
        except Exception as e:
            actions.append(f"Failed to remove legacy service file: {e}")
            
    # 2. Desktop launcher override cleanup
    desktop_override_path = os.path.join(home, ".local", "share", "applications", "claude-desktop.desktop")
    if os.path.exists(desktop_override_path):
        # Check if it references our old launch wrapper
        try:
            with open(desktop_override_path, 'r') as f:
                content = f.read()
            if 'launch-wrapper.sh' in content:
                actions.append("Found legacy desktop launcher pointing to 'launch-wrapper.sh'.")
                os.remove(desktop_override_path)
                actions.append(f"Successfully deleted legacy desktop override: {desktop_override_path}")
                # Update desktop database
                is_root = os.getuid() == 0
                cmd_prefix = f"sudo -u {username} " if is_root and username != 'root' else ""
                os.system(f"{cmd_prefix}update-desktop-database {home}/.local/share/applications >/dev/null 2>&1")
        except Exception as e:
            actions.append(f"Failed to process or remove legacy desktop launcher: {e}")
            
    return actions

def install_patch():
    """
    Installs the RTL patch.
    
    Returns:
        tuple: (success_bool, message_str)
    """
    asar_path, backup_path = get_asar_paths()
    if not asar_path:
        return False, "Unsupported operating system."
        
    if not os.path.exists(asar_path):
        return False, f"Claude Desktop installation not found (looked for {asar_path})."
        
    status = check_status()
    if not status["write_permission"]:
        return False, f"Permission denied. Please run this command with administrative privileges (e.g. using 'sudo')."
        
    # 1. Clean legacy components if present
    clean_legacy_components()
    
    # 2. Create backup if not exists
    if not os.path.exists(backup_path):
        try:
            shutil.copy2(asar_path, backup_path)
            print(f"Created backup of original ASAR at: {backup_path}")
        except Exception as e:
            return False, f"Failed to create backup: {e}"
            
    # 3. Patch the ASAR file
    def append_rtl_code(original_bytes):
        # Strip any existing injection markers to ensure a clean update
        start_marker = MARKER_START.encode('utf-8')
        end_marker = MARKER_END.encode('utf-8')
        if start_marker in original_bytes and end_marker in original_bytes:
            idx_start = original_bytes.find(start_marker)
            idx_end = original_bytes.find(end_marker) + len(end_marker)
            original_bytes = original_bytes[:idx_start] + original_bytes[idx_end:]
            
        patched_bytes = original_bytes + MARKER_START.encode('utf-8') + RTL_JS_PAYLOAD.encode('utf-8') + MARKER_END.encode('utf-8')
        return patched_bytes
        
    try:
        target_modifiers = {path: append_rtl_code for path in TARGET_PRELOAD_PATHS}
        modify_files_in_asar(asar_path, target_modifiers)
        return True, "RTL support successfully patched into Claude Desktop!"
    except Exception as e:
        # Attempt to restore from backup if patch failed
        if os.path.exists(backup_path):
            try:
                shutil.copy2(backup_path, asar_path)
                print("Restored original ASAR from backup after patch failure.")
            except Exception:
                pass
        return False, f"Patch failed: {e}"

def uninstall_patch():
    """
    Uninstalls the RTL patch and restores the backup.
    
    Returns:
        tuple: (success_bool, message_str)
    """
    asar_path, backup_path = get_asar_paths()
    if not asar_path:
        return False, "Unsupported operating system."
        
    status = check_status()
    if not status["asar_exists"]:
        return False, f"Claude Desktop installation not found at {asar_path}."
        
    if not status["write_permission"]:
        return False, f"Permission denied. Please run this command with administrative privileges (e.g. using 'sudo')."
        
    # Check if backup exists
    if not status["backup_exists"]:
        return False, f"Uninstall failed: Backup file {backup_path} does not exist. Cannot restore to original state safely."
        
    try:
        # Atomic restore
        temp_fd, temp_path = tempfile.mkstemp(dir=os.path.dirname(asar_path), suffix=".asar.tmp")
        os.close(temp_fd)
        shutil.copy2(backup_path, temp_path)
        os.replace(temp_path, asar_path)
        
        # Clean legacy services too
        clean_legacy_components()
        
        return True, "RTL patch uninstalled and original Claude Desktop restored successfully."
    except Exception as e:
        return False, f"Restore failed: {e}"
