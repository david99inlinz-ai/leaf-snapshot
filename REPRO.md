# Missing directory regression

The [pinned snapshot script](https://github.com/poteto/brainmaxxing/blob/ec4d8e43dee639d6f5d94aed3ca16af7b298ecfc/.agents/skills/meditate/scripts/snapshot.sh#L6-L17) truncates its output before attempting to discover files. A missing directory can therefore leave an empty snapshot and a successful process exit. [Upstream PR 2](https://github.com/poteto/brainmaxxing/pull/2) describes the issue and proposes an early directory check.

## Isolated comparison

Only synthetic data in a disposable directory was used. The original 510-byte shell script was checked against commit `ec4d8e43dee639d6f5d94aed3ca16af7b298ecfc` (SHA-256 `94b29b326ae4065b1300ac4fdde04152616cbf1d537b0f08e46d90b181911b07`). The fixture started with an output containing the 14 bytes `prior snapshot`. One source path was absent. A separate valid directory named `available` held `one.md` containing `Example` and `two.md` containing `Another`, with no trailing newlines.

| Case | Original script | With [guard.patch](guard.patch) |
| --- | --- | --- |
| Missing source | Exit 0, file truncated to 0 bytes | Exit 1, original 14 bytes intact |
| Valid source | Exit 0, 68 bytes | Exit 0, identical 68 bytes |

The patch checks that the directory exists before truncation. We applied it to the pinned file, checked the exact bytes against the tested version and reversed it to the original digest. It only addresses the missing-directory failure. It does not stage a full replacement or protect against later read failures. Never test the original script with an important file.

## Standalone checks

The independent Python implementation uses JSON-quoted relative paths and an explicit replacement flag. Its output format differs from the upstream shell format.

```sh
python -B -m unittest -v test_leaf_snapshot
```

The tests use temporary directories. They check explicit replacement, sorted recursive selection, Unicode filenames, original CRLF bytes, empty and invalid sources, invalid destinations, rejection of partial reads and a simulated rename failure. A separate command-line run verified creation, preserving the prior file after a missing source, refusal without `--replace` and a two-note update.

The patch retains context from poteto/brainmaxxing, copyright 2026 Lauren Tan, under the [upstream MIT license](https://github.com/poteto/brainmaxxing/blob/ec4d8e43dee639d6f5d94aed3ca16af7b298ecfc/LICENSE). The bundled [LICENSE](LICENSE) preserves this credit. No upstream repository was changed.
