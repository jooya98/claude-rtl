#!/usr/bin/env python3
"""
claude-rtl: watches Claude Desktop's Chrome DevTools Protocol debug port
and injects per-paragraph RTL/LTR bidi handling into every page target,
same logic as the "Claude RTL" browser extensions (Persian/Arabic/Hebrew
paragraphs go RTL, code blocks and Latin-only text stay LTR).

Requires Claude Desktop to be launched with:
    --remote-debugging-port=127.0.0.1:9333
(see launch-wrapper.sh)
"""
import json
import time
import threading
import urllib.request
import websocket

DEBUG_PORT = 9333
BASE = f"http://127.0.0.1:{DEBUG_PORT}"
POLL_INTERVAL = 2

INJECT_JS = r"""
(function() {
  if (window.__claudeRtlInstalled) return;
  window.__claudeRtlInstalled = true;

  const RTL_CHAR = /[\u0591-\u07FF\uFB1D-\uFDFD\uFE70-\uFEFC]/;
  const LATIN_CHAR = /[A-Za-z]/;

  function firstStrongDir(text) {
    for (const ch of text) {
      if (RTL_CHAR.test(ch)) return 'rtl';
      if (LATIN_CHAR.test(ch)) return 'ltr';
    }
    return null;
  }

  function isCodeish(el) {
    if (!el || !el.closest) return false;
    return !!el.closest('pre, code, kbd, samp, .cm-editor, .monaco-editor, [class*="code-block"], [class*="language-"]');
  }

  function applyTo(el) {
    if (!el || el.nodeType !== 1) return;
    if (isCodeish(el)) return;
    const text = el.textContent || '';
    if (!text.trim()) return;
    const dir = firstStrongDir(text);
    if (!dir) return;
    if (el.getAttribute('dir') !== dir) {
      el.setAttribute('dir', dir);
      el.style.unicodeBidi = 'plaintext';
      el.style.textAlign = dir === 'rtl' ? 'right' : 'left';
    }
  }

  const SELECTOR = 'p, li, h1, h2, h3, h4, h5, h6, td, th, blockquote, div';

  function walk(root) {
    if (!root || root.nodeType !== 1) return;
    if (root.matches && root.matches(SELECTOR)) applyTo(root);
    if (root.querySelectorAll) root.querySelectorAll(SELECTOR).forEach(applyTo);
  }

  walk(document.body);

  const observer = new MutationObserver((mutations) => {
    for (const m of mutations) {
      if (m.type === 'characterData' && m.target.parentElement) {
        applyTo(m.target.parentElement);
      }
      if (m.addedNodes) m.addedNodes.forEach((n) => walk(n));
    }
  });
  if (document.body) {
    observer.observe(document.body, { childList: true, subtree: true, characterData: true });
  }

  setInterval(() => walk(document.body), 3000);
  console.log('[claude-rtl] injected');
})();
"""


def get_targets():
    with urllib.request.urlopen(f"{BASE}/json", timeout=3) as r:
        return json.loads(r.read())


def attach(target):
    ws_url = target.get("webSocketDebuggerUrl")
    if not ws_url:
        return None
    ws = websocket.create_connection(ws_url, timeout=5)
    msg_id = 1

    def send(method, params=None):
        nonlocal msg_id
        ws.send(json.dumps({"id": msg_id, "method": method, "params": params or {}}))
        msg_id += 1
        return ws.recv()

    send("Page.enable")
    send("Runtime.enable")
    send("Page.addScriptToEvaluateOnNewDocument", {"source": INJECT_JS})
    send("Runtime.evaluate", {"expression": INJECT_JS})

    def keepalive():
        try:
            while True:
                ws.recv()
        except Exception:
            pass

    threading.Thread(target=keepalive, daemon=True).start()
    return ws


def main():
    attached = {}
    print("claude-rtl: watching for Claude Desktop debug targets...", flush=True)
    while True:
        try:
            targets = get_targets()
            live_ids = set()
            for t in targets:
                if t.get("type") != "page":
                    continue
                tid = t["id"]
                live_ids.add(tid)
                if tid not in attached:
                    try:
                        ws = attach(t)
                        if ws:
                            attached[tid] = ws
                            print(f"claude-rtl: attached to {t.get('title', tid)!r}", flush=True)
                    except Exception as e:
                        print(f"claude-rtl: failed to attach to {tid}: {e}", flush=True)
            for tid in list(attached):
                if tid not in live_ids:
                    try:
                        attached[tid].close()
                    except Exception:
                        pass
                    del attached[tid]
                    print(f"claude-rtl: target {tid} closed", flush=True)
        except Exception:
            pass
        time.sleep(POLL_INTERVAL)


if __name__ == "__main__":
    main()
