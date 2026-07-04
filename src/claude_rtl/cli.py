"""
cli.py - Command Line Interface for claude-rtl.
"""

import argparse
import sys
import os
from .injector import install_patch, uninstall_patch, check_status, get_real_user

VERSION = "1.0.0"

def print_banner():
    print("""==================================================
  Claude Desktop Right-to-Left (RTL) Patch Tool
  Version: {}
===================================================""".format(VERSION))

def handle_status(args):
    status = check_status()
    print_banner()
    print(f"Target ASAR:       {status['asar_path'] or 'Unsupported OS'}")
    print(f"ASAR Found:        {'Yes' if status['asar_exists'] else 'No'}")
    print(f"Backup Found:      {'Yes' if status['backup_exists'] else 'No'}")
    print(f"Patch Installed:   {'Yes (Active)' if status['installed'] else 'No'}")
    print(f"Write Access:      {'Granted' if status['write_permission'] else 'Denied (Requires Admin/Sudo)'}")
    print(f"Legacy Daemon Active: {'Yes (Will be cleaned up on install)' if status['legacy_active'] else 'No'}")
    
    # Advice based on status
    print("\nStatus Summary:")
    if status['installed']:
        print("[ACTIVE] Claude Desktop RTL support is active and running.")
    elif not status['asar_exists']:
        print("[ERROR] Claude Desktop is not installed or the installation path could not be resolved.")
    elif not status['write_permission']:
        print("[WARNING] Patch is NOT installed. You need to run this command with administrative rights to install the patch.")
        print("Suggestion: Run 'sudo claude-rtl install' or 'sudo python3 -m claude_rtl install'")
    else:
        print("[READY] Patch is NOT installed, but you have permissions. Run 'claude-rtl install' to patch.")

def handle_install(args):
    print_banner()
    print("Initializing installation...")
    success, message = install_patch()
    if success:
        print(f"\n[SUCCESS] {message}")
        print("Please restart Claude Desktop to apply the changes.")
    else:
        print(f"\n[FAILED] {message}")
        sys.exit(1)

def handle_uninstall(args):
    print_banner()
    print("Initializing uninstallation...")
    success, message = uninstall_patch()
    if success:
        print(f"\n[SUCCESS] {message}")
        print("Please restart Claude Desktop to complete the restore.")
    else:
        print(f"\n[FAILED] {message}")
        sys.exit(1)

def handle_diagnose(args):
    print_banner()
    print("Running Diagnostics...\n")
    
    # Get current user details
    username, home = get_real_user()
    print(f"Current OS:          {sys.platform}")
    print(f"Current Script User: {username}")
    print(f"User Home Directory: {home}")
    print(f"Process UID:         {os.getuid() if hasattr(os, 'getuid') else 'N/A'}")
    
    status = check_status()
    print(f"ASAR Path:           {status['asar_path']}")
    if status['asar_exists']:
        print(f"  File Size:         {os.path.getsize(status['asar_path'])} bytes")
        print(f"  Writable:          {status['write_permission']}")
    else:
        print("  File Status:       NOT FOUND")
        
    print(f"Backup Path:         {status['backup_path']}")
    if status['backup_exists']:
        print(f"  Backup Size:       {os.path.getsize(status['backup_path'])} bytes")
    else:
        print("  Backup Status:     NOT FOUND")
        
    print("\nLegacy Service Verification:")
    service_path = os.path.join(home, ".config", "systemd", "user", "claude-rtl.service")
    print(f"  Service Path:      {service_path}")
    print(f"  Service Exists:    {os.path.exists(service_path)}")
    
    desktop_path = os.path.join(home, ".local", "share", "applications", "claude-desktop.desktop")
    print(f"  Desktop Shortcut:  {desktop_path}")
    print(f"  Shortcut Exists:   {os.path.exists(desktop_path)}")
    
    print("\nDiagnostics complete.")

def main():
    parser = argparse.ArgumentParser(
        description="A utility to safely patch Claude Desktop for Right-to-Left (RTL) support."
    )
    parser.add_argument(
        '-v', '--version', action='version', version=f"claude-rtl v{VERSION}"
    )
    
    subparsers = parser.add_subparsers(dest="command", help="Available commands")
    
    # Status command
    status_parser = subparsers.add_parser('status', help='Check the status of the RTL patch')
    status_parser.set_defaults(func=handle_status)
    
    # Install command
    install_parser = subparsers.add_parser('install', help='Safely install the RTL patch')
    install_parser.set_defaults(func=handle_install)
    
    # Uninstall command
    uninstall_parser = subparsers.add_parser('uninstall', help='Uninstall the patch and restore default state')
    uninstall_parser.set_defaults(func=handle_uninstall)
    
    # Diagnose command
    diagnose_parser = subparsers.add_parser('diagnose', help='Run diagnostic verification')
    diagnose_parser.set_defaults(func=handle_diagnose)
    
    # Default to status if no command given
    args = parser.parse_args()
    if not args.command:
        args = parser.parse_args(['status'])
        
    args.func(args)

if __name__ == '__main__':
    main()

