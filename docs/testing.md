# Testing

## Running the unit tests

From the repository root:

```sh
python3 -m unittest discover -s daemon/tests
```

The tests use only the standard library and need no running daemon, no
`rsync` and no socket. At the time of writing the suite runs 19 tests. Each
test file can also be run directly (see its docstring).

## What is covered

| File | Covers |
|---|---|
| `daemon/tests/test_remote_spec.py` | `is_remote_spec` (local paths, `user@host:path`, `rsync://` exclusion) and `_validate_enqueue` rejecting remote to remote while allowing a remote source with a local destination. |
| `daemon/tests/test_gvfs_dest.py` | `is_gvfs_dest` for gvfs and non-gvfs paths, and the exact argv from `build_rsync_args` for gvfs copy, gvfs move (`--remove-source-files` before `--`), local copy and remote copy. |
| `daemon/tests/test_archive.py` | `archive_kind` for supported names, `Tracker` byte accounting for tar and zip lines and for unzip using central directory sizes, and `_validate_archive` rules for compress and extract. |

## What is not covered

- The scheduler, pause, resume, cancel, reorder and persistence paths of
  `TransferDaemon`.
- Running a real `rsync`, `tar`, `zip` or `unzip` job end to end.
- `_apply_progress` and `PROGRESS_RE` against real rsync output (see
  [Known Gaps](known-gaps.md)).
- The socket server and `ftctl`.
- The QML panel and `Model.js`.

## Checking a real MTP phone safely

Unit tests only check the argv. To see the gvfs branch work, use a phone
and a throwaway folder.

1. Unlock the phone, set USB mode to file transfer, and mount it with the
   file manager or `gio mount`. The mount appears under
   `/run/user/<uid>/gvfs/mtp:host=.../`.
2. Create an empty scratch folder on the phone (for example inside
   `Download`) and copy only into that folder.
3. Use a small test source, such as a few files you can regenerate. Prefer
   `--copy`. A `--move` deletes the local sources once rsync reports
   success.
4. Queue it:

   ```sh
   ftctl enqueue --copy "/run/user/$UID/gvfs/mtp:host=<name>/<storage>/Download/ft-test" ~/ft-test-files/*
   ftctl list
   ```

5. Confirm the job reaches `done` and the files are on the phone. An exit
   code 23 or a `mkstemp` error in the job's `error` field means the gvfs
   branch was not taken or the flags no longer fit the mount.
6. To see the exact flags used, run the same pure function the daemon uses:

   ```sh
   python3 -c "import sys; sys.path.insert(0,'daemon'); import filetransferd as f; print(f.TransferDaemon.build_rsync_args(['/tmp/a'], '/run/user/1000/gvfs/mtp:host=X/y', 'copy'))"
   ```

7. Delete the scratch folder on the phone afterwards. Do not point a test at
   the phone's top level or at folders holding data you want to keep.

The daemon log is `~/.local/state/filetransferd/daemon.log` (or under
`$XDG_STATE_HOME`), and `systemctl --user status filetransferd.service`
shows the service state.
