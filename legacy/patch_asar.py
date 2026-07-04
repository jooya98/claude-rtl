#!/usr/bin/env python3
import os
import shutil

ASAR_PATH = "/usr/lib/claude-desktop/resources/app.asar"
BACKUP_PATH = "/usr/lib/claude-desktop/resources/app.asar.bak"

TARGET = b"G$(process.argv)&&!bD()&&process.exit(1);"
REPLACEMENT = b"G$(process.argv)&&false&&process.exit(1);"

def main():
    if not os.path.exists(ASAR_PATH):
        print(f"Error: {ASAR_PATH} not found.")
        return

    # Create a backup if it does not exist yet
    if not os.path.exists(BACKUP_PATH):
        print(f"Creating backup of original ASAR at: {BACKUP_PATH}")
        shutil.copy2(ASAR_PATH, BACKUP_PATH)
    else:
        print(f"Backup already exists at: {BACKUP_PATH}")

    # Read the ASAR content
    with open(ASAR_PATH, "rb") as f:
        content = f.read()

    orig_len = len(content)
    count = content.count(TARGET)

    if count == 0:
        # Check if it was already patched
        if content.count(REPLACEMENT) > 0:
            print("ASAR is already patched! Nothing to do.")
            return
        print("Error: Target pattern not found in app.asar. It might be already modified or a different version.")
        return

    if count > 1:
        print(f"Error: Target pattern found multiple times ({count}). Aborting to prevent corruption.")
        return

    # Perform the replacement
    new_content = content.replace(TARGET, REPLACEMENT)
    new_len = len(new_content)

    if orig_len != new_len:
        print(f"Error: Length mismatch after replacement (Original: {orig_len}, New: {new_len}). Aborting.")
        return

    # Write patched file back
    with open(ASAR_PATH, "wb") as f:
        f.write(new_content)

    print("Success: app.asar successfully patched inline!")

if __name__ == "__main__":
    main()
