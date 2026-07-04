#!/usr/bin/env bash
# Launches Claude Desktop with the CDP debug port open (only on the
# first/primary instance) so the claude-rtl injector can attach.

REAL_BIN=/usr/lib/claude-desktop/claude-desktop

# Check if the Claude Desktop process is already running for the current user.
# (If any "claude-desktop" process exists, the single-instance lock is active.)
if pgrep -u "$USER" -x "claude-desktop" >/dev/null 2>&1; then
    # Already running: single-instance lock just forwards this request to the
    # running instance (e.g. "New chat" action); the debug port stays as-is.
    exec "$REAL_BIN" "$@"
else
    # First instance: pass the debug port and allow remote origins so CDP attaches.
    exec "$REAL_BIN" --remote-debugging-port=9333 --remote-allow-origins=* "$@"
fi
