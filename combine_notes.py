#!/usr/bin/env python3
"""
combine_notes.py
Reads all open Notepad++ unsaved "new N" tabs via session.xml,
matches each to its backup file to recover the timestamp,
then writes a single combined file sorted chronologically and opens it in N++.
"""

import os
import re
import sys
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from datetime import datetime
from typing import Optional, List, Tuple

APPDATA = Path(os.environ.get("APPDATA", "")).expanduser()
NPP_DIR = APPDATA / "Notepad++"
BACKUP_DIR = NPP_DIR / "backup"
SESSION_FILE = NPP_DIR / "session.xml"

NPP_EXE_CANDIDATES = [
    Path(r"C:\Program Files\Notepad++\notepad++.exe"),
    Path(r"C:\Program Files (x86)\Notepad++\notepad++.exe"),
]

# Matches @YYYY-MM-DD_HHMMSS at end of the filename stem
TIMESTAMP_RE = re.compile(r"@(\d{4}-\d{2}-\d{2})_(\d{6})$")
# Matches unsaved tab display names like "new 1", "new 51"
NEW_N_RE = re.compile(r"^new\s+\d+$", re.IGNORECASE)


def find_notepadpp() -> Optional[Path]:
    for path in NPP_EXE_CANDIDATES:
        if path.exists():
            return path
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Notepad++") as key:
            value, _ = winreg.QueryValueEx(key, "")
            candidate = Path(value) / "notepad++.exe"
            if candidate.exists():
                return candidate
    except Exception:
        pass
    return None


def parse_timestamp(backup_path: Path) -> datetime:
    m = TIMESTAMP_RE.search(backup_path.stem)
    if m:
        return datetime.strptime(f"{m.group(1)} {m.group(2)}", "%Y-%m-%d %H%M%S")
    # Fallback: use file mtime if no embedded timestamp
    return datetime.fromtimestamp(backup_path.stat().st_mtime)


def display_name(backup_path: Path) -> str:
    """Extract 'new 51' from stem 'new 51@2026-06-20_130112'."""
    stem = backup_path.stem
    at_idx = stem.find("@")
    return stem[:at_idx] if at_idx != -1 else stem


def resolve_backup(filename: str, backup_filepath: str) -> Optional[Path]:
    """
    Given the two relevant attributes from a session.xml <File> element,
    return the Path to the actual backup file or None if not resolvable.

    N++ stores unsaved tabs in one of these ways depending on version:
      A) backupFilePath="C:\\...\\backup\\new 51@2026-06-20_130112"  filename="new 51"
      B) filename="C:\\...\\backup\\new 51@2026-06-20_130112"        backupFilePath=""
      C) filename="new 51"  (no backupFilePath) — scan backup dir by prefix
    """
    # Case A: backupFilePath is populated. If that file is gone, the tab was closed
    # after session.xml was last written, so skip it: scanning by name (Case C) would
    # match an old leftover backup from an unrelated tab with the same number.
    if backup_filepath:
        p = Path(backup_filepath)
        return p if p.exists() else None

    # Case B: filename IS the backup path
    fp = Path(filename)
    if TIMESTAMP_RE.search(fp.stem) and fp.exists():
        return fp

    # Case C: filename is "new N" with no path info — scan backup dir
    base = fp.name
    if NEW_N_RE.match(base):
        candidates = sorted(
            BACKUP_DIR.glob(f"{base}@*"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        if candidates:
            return candidates[0]

    return None


def collect_entries() -> List[Tuple[Path, datetime]]:
    if not SESSION_FILE.exists():
        sys.exit(f"session.xml not found at:\n  {SESSION_FILE}\nIs Notepad++ installed?")

    tree = ET.parse(SESSION_FILE)
    seen: set = set()
    entries: List[Tuple[Path, datetime]] = []

    for elem in tree.getroot().iter("File"):
        filename = elem.get("filename", "")
        backup_filepath = elem.get("backupFilePath", "")

        # Skip entries that clearly point to normal saved files (not unsaved new-N tabs)
        base = Path(filename).name
        is_new_n = bool(NEW_N_RE.match(base))
        is_in_backup_dir = str(BACKUP_DIR).lower() in filename.lower()
        backup_is_in_backup_dir = str(BACKUP_DIR).lower() in backup_filepath.lower()

        if not (is_new_n or is_in_backup_dir or backup_is_in_backup_dir):
            continue

        bp = resolve_backup(filename, backup_filepath)
        if bp is None or bp in seen:
            continue

        seen.add(bp)
        entries.append((bp, parse_timestamp(bp)))

    return entries


def format_output(entries: List[Tuple[Path, datetime]]) -> str:
    sorted_entries = sorted(entries, key=lambda x: x[1])
    sep = "=" * 80
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    lines = [
        f"Combined Notes  —  generated {now}",
        f"Entries: {len(sorted_entries)}",
        "",
    ]

    for bp, ts in sorted_entries:
        lines += [
            sep,
            f"TAB:       {display_name(bp)}",
            f"TIMESTAMP: {ts.strftime('%Y-%m-%d %H:%M:%S')}",
            sep,
        ]
        try:
            content = bp.read_text(encoding="utf-8", errors="replace").strip()
        except Exception as exc:
            content = f"[Error reading file: {exc}]"

        lines.append(content if content else "[empty tab]")
        lines.append("")

    return "\n".join(lines)


def main() -> None:
    npp_exe = find_notepadpp()
    if npp_exe is None:
        sys.exit(
            "Could not find notepad++.exe.\n"
            "Add its install path to NPP_EXE_CANDIDATES at the top of combine_notes.py."
        )

    entries = collect_entries()
    if not entries:
        sys.exit("No unsaved 'new N' tabs found in the current session. Nothing to combine.")

    output_text = format_output(entries)

    # Write to a named temp file; delete=False so N++ can hold it open after we exit
    with tempfile.NamedTemporaryFile(
        mode="w",
        suffix=".txt",
        prefix="combined_notes_",
        delete=False,
        encoding="utf-8",
    ) as f:
        f.write(output_text)
        out_path = f.name

    subprocess.Popen([str(npp_exe), out_path])
    print(f"Opened in Notepad++: {out_path}")


if __name__ == "__main__":
    main()
