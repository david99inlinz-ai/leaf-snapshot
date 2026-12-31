import argparse
import json
import os
import stat
import sys
import tempfile
from pathlib import Path


def ordinary(info):
    return not (stat.S_ISLNK(info.st_mode) or
                getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def files(root):
    todo = [root]
    result = []
    while todo:
        with os.scandir(todo.pop()) as entries:
            for item in entries:
                if item.name in {".git", "node_modules"}:
                    continue
                info = os.stat(item.path, follow_symlinks=False)
                if not ordinary(info):
                    raise ValueError(f"linked entry: {item.name}")
                if stat.S_ISDIR(info.st_mode):
                    todo.append(Path(item.path))
                elif item.name.lower().endswith(".md"):
                    if not stat.S_ISREG(info.st_mode):
                        raise ValueError(f"not a regular file: {item.name}")
                    path = Path(item.path)
                    result.append((path.relative_to(root).as_posix(), info))
    if not result:
        raise ValueError("no Markdown files")
    return sorted(result, key=lambda row: row[0])


def signature(info):
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def inventory(entries):
    return [(name, signature(info)) for name, info in entries]


def snapshot(source, output, *, replace=False):
    source, output = Path(source), Path(output)
    root_info = source.lstat()
    if not stat.S_ISDIR(root_info.st_mode) or not ordinary(root_info):
        raise ValueError("source must be an ordinary directory")
    root = source.resolve(strict=True)
    parent = output.parent.resolve(strict=True)
    target = parent / output.name
    if parent.is_relative_to(root) or target == root:
        raise ValueError("place the output outside the source")
    try:
        existing = target.lstat()
    except FileNotFoundError:
        existing = None
    if existing is not None:
        if not replace:
            raise FileExistsError("use --replace to update an existing snapshot")
        if not ordinary(existing) or not stat.S_ISREG(existing.st_mode):
            raise ValueError("expected a regular output file")
    entries = files(root)
    fd, temporary = tempfile.mkstemp(dir=parent, prefix=".leaf-", suffix=".tmp")
    staged = Path(temporary)
    try:
        with os.fdopen(fd, "wb") as stream:
            for name, before in entries:
                with (root / name).open("rb") as source_file:
                    data = source_file.read()
                    if signature(before) != signature(os.fstat(source_file.fileno())):
                        raise OSError(f"input changed during read: {name}")
                data.decode("utf-8")
                heading = json.dumps(name, ensure_ascii=False)
                stream.write(f"=== {heading} ===\n".encode("utf-8"))
                stream.write(data)
                stream.write(b"\n\n")
            stream.flush()
            os.fsync(stream.fileno())
        if inventory(files(root)) != inventory(entries):
            raise OSError("input inventory changed, try again")
        if existing is None:
            os.link(staged, target)
        else:
            if signature(existing) != signature(target.lstat()):
                raise OSError("destination changed, try again")
            os.replace(staged, target)
    finally:
        staged.unlink(missing_ok=True)
    return len(entries)


def main():
    parser = argparse.ArgumentParser(description="Bundle local Markdown files into one UTF-8 snapshot.")
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--replace", action="store_true", help="replace an existing snapshot after successful staging")
    args = parser.parse_args()
    try:
        count = snapshot(args.source, args.output, replace=args.replace)
    except (OSError, ValueError, RuntimeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(json.dumps({"files": count, "output": str(args.output)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
