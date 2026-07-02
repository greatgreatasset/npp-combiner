# npp-combiner

Combines all your unsaved Notepad++ "new N" tabs into a single chronologically-sorted file, then opens it in Notepad++.

## How it works

Notepad++ keeps unsaved tabs (like "new 1", "new 51", etc.) alive across restarts by backing them up to `%APPDATA%\Notepad++\backup` and tracking them in `session.xml`. This script:

1. Parses `session.xml` to find all currently open "new N" tabs.
2. Resolves each one to its backup file to recover its original timestamp.
3. Writes a single combined file with all tab contents, sorted oldest to newest, and opens it in Notepad++.

Handy for cleaning up scratch notes that piled up as untitled tabs.

## Usage

```
combine_notes.bat
```

or directly:

```
python combine_notes.py
```

Requires Python 3 and a Windows install of Notepad++.
