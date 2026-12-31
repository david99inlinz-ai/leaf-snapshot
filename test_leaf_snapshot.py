import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from leaf_snapshot import snapshot


ERRORS = (ValueError, OSError)


class LeafSnapshotTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.source = self.root / "source"
        self.source.mkdir()
        self.output = self.root / "snapshot.txt"

    def put(self, relative, payload):
        path = self.source / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)
        return path

    def tree(self):
        return {p.relative_to(self.root).as_posix(): p.read_bytes() if p.is_file() else None
                for p in self.root.rglob("*")}

    def test_new_snapshot_and_heading_bytes(self):
        path = self.put("notes/a.md", b"body without trailing newline")
        count = snapshot(self.source, self.output)
        self.assertIs(type(count), int)
        self.assertEqual(count, 1)
        self.assertEqual(self.output.read_bytes(),
                         b'=== "notes/a.md" ===\nbody without trailing newline\n\n')
        self.assertEqual(path.read_bytes(), b"body without trailing newline")

    def test_recursive_filter_and_unicode_path_order(self):
        expected_paths = ["a/b.MD", "m.md", "z.md", "文/日本 語.md"]
        for relative in reversed(expected_paths):
            self.put(relative, ("data " + relative).encode("utf-8"))
        for relative in [".git/top.md", "a/.git/hidden.md", "node_modules/root.md",
                         "vendor/node_modules/deep/other.MD", "a/notes.txt", "tail.md.bak"]:
            self.put(relative, b"excluded content")
        self.assertEqual(snapshot(self.source, self.output), 4)
        lines = self.output.read_bytes().decode("utf-8").split("\n")
        self.assertEqual(len(lines), 3 * len(expected_paths) + 1)
        self.assertEqual(lines[-1], "")
        for index, path in enumerate(expected_paths):
            heading, content, gap = lines[3*index:3*index+3]
            self.assertTrue(heading.startswith("=== ") and heading.endswith(" ==="))
            self.assertEqual(json.loads(heading[4:-4]), path)
            self.assertEqual((content, gap), ("data " + path, ""))

    def test_japanese_filename_crlf_and_final_newline_preserved(self):
        raw = "序文  \r\n\r\n最後\t\r\n".encode("utf-8")
        original = self.put("日本語 空白.md", raw)
        self.assertEqual(snapshot(self.source, self.output), 1)
        header, sep, body = self.output.read_bytes().partition(b"\n")
        self.assertEqual(sep, b"\n")
        self.assertTrue(header.startswith(b"=== ") and header.endswith(b" ==="))
        self.assertEqual(json.loads(header[4:-4]), "日本語 空白.md")
        self.assertEqual(body, raw + b"\n\n")
        self.assertEqual(original.read_bytes(), raw)

    def test_replace_is_explicit_and_source_remains_unchanged(self):
        original = self.put("one.md", b"new source")
        self.output.write_bytes(b"previous snapshot")
        before = self.tree()
        with self.assertRaises(ERRORS):
            snapshot(self.source, self.output)
        self.assertEqual(self.tree(), before)
        self.assertEqual(snapshot(self.source, self.output, replace=True), 1)
        self.assertEqual(self.output.read_bytes(), b'=== "one.md" ===\nnew source\n\n')
        self.assertEqual(original.read_bytes(), b"new source")
        self.assertEqual(set(self.tree()), set(before))

    def test_decode_failure_after_valid_file_does_not_publish_partial_output(self):
        self.put("a-ok.md", b"first file")
        self.put("z-bad.md", b"second \xff")
        for existing in (False, True):
            with self.subTest(existing=existing):
                if existing:
                    self.output.write_bytes(b"keep this snapshot")
                before = self.tree()
                with self.assertRaises(ERRORS):
                    snapshot(self.source, self.output, replace=existing)
                self.assertEqual(self.tree(), before)

    def test_replace_failure_restores_original_and_leaves_no_staging_files(self):
        self.put("good.md", b"replacement body")
        self.output.write_bytes(b"previous complete snapshot")
        before = self.tree()
        with patch("leaf_snapshot.os.replace", side_effect=OSError("synthetic rename failure")) as rename:
            with self.assertRaises(ERRORS):
                snapshot(self.source, self.output, replace=True)
        self.assertTrue(rename.called)
        self.assertEqual(self.tree(), before)

    def test_empty_missing_and_non_directory_sources(self):
        plain_file = self.root / "regular.txt"
        plain_file.write_bytes(b"synthetic non-directory")
        for source in (self.source, self.root/"missing", plain_file):
            with self.subTest(source=source):
                before = self.tree()
                with self.assertRaises(ERRORS):
                    snapshot(source, self.output)
                self.assertEqual(self.tree(), before)

    def test_output_in_source_refused_for_new_and_existing_target(self):
        original = self.put("nested/notes.md", b"never replace")
        for target in (self.source/"unwanted.txt", self.source/"nested"/"snapshot.md", original):
            with self.subTest(target=target):
                before = self.tree()
                with self.assertRaises(ERRORS):
                    snapshot(self.source, target, replace=True)
                self.assertEqual(self.tree(), before)

    def test_output_directory_and_missing_parent_preserved(self):
        self.put("okay.md", b"valid")
        directory = self.root / "destination"
        directory.mkdir()
        for target in (directory, self.root/"absent"/"snapshot.txt"):
            with self.subTest(target=target):
                before = self.tree()
                with self.assertRaises(ERRORS):
                    snapshot(self.source, target, replace=True)
                self.assertEqual(self.tree(), before)


if __name__ == "__main__":
    unittest.main()
