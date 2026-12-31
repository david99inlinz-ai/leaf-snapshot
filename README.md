# Leaf Snapshot

Combine a folder of Markdown notes into one readable text file. If a drive is disconnected, the source is empty, a note cannot be decoded, or the final replacement fails, the existing snapshot stays in place.

Python 3.11+ using only the standard library. The tool works locally. It reads only the source tree you select and writes to a separate location.

## Quick start

Given a directory named `notes` containing at least one UTF-8 Markdown file, run these commands from its parent.

```sh
python -B leaf_snapshot.py notes snapshot.txt
python -B leaf_snapshot.py notes snapshot.txt --replace
python -B -m unittest -v test_leaf_snapshot
```

The first command refuses to overwrite an existing path. The second explicitly allows a regular file to be replaced after staging succeeds. The destination directory must already exist outside the source tree. Success prints a JSON object with the file count and output path. Input or filesystem errors print a diagnostic to stderr and return exit code 2.

## File format

Leaf Snapshot searches recursively for names ending in `.md` (case-insensitive), skipping entries named `.git` and `node_modules`. Other hidden notes are included. Check your source before sharing the resulting file. Paths are relative to the source, ordered by Unicode code point and separated with forward slashes.

Each section starts with a JSON-quoted name and a line feed. The original UTF-8 bytes follow unchanged, including any existing CRLF line endings. Two LF bytes separate sections.

```text
=== "chapter 1/intro.md" ===
Opening notes

=== "chapter 2/todo.md" ===
Check examples
```

The file is designed for reading. It is not a reversible archive. Headings can also occur in the original content, and file metadata is omitted.

## Library

```python
from pathlib import Path
from leaf_snapshot import snapshot

count = snapshot(Path("notes"), Path("snapshot.txt"), replace=True)
print(count)
```

The function returns the number of input files or raises an exception on failure. The implementation sorts names in memory and reads one note at a time. It rejects linked entries in the selected tree, unreadable inputs, empty selections and in-tree destinations. A second inventory checks for files added, removed or changed during the read.

## Publishing behavior and limits

A temporary file in the destination directory is flushed and synced before publication. Creating a new target uses a hard link so an existing file cannot be overwritten. Updating an existing target uses `os.replace` after rechecking its metadata. Filesystems without hard-link support may refuse new outputs. An existing output is replaced with the temporary file's permissions.

Use with a stable source and one writer per destination. Metadata checks can miss changes with identical timestamps and lengths. They cannot exclude a race after the final check. The tool does not lock readers, guarantee directory durability across a power failure or keep generations after a successful update. If interrupted, an unreferenced `.leaf-*.tmp` file may remain. A cleanup failure after successful publication can still report an error. Inspect the destination before retrying.

[Reproduction and upstream credit](REPRO.md) · [MIT license](LICENSE)
