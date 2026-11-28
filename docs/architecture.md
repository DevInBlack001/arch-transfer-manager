# Architecture

A copy or move started from a file manager normally dies with that file
manager. This project moves the work into a separate per-user daemon that
systemd restarts on failure and that keeps its queue on disk. The panel and
the CLI are thin clients of that daemon.

## Components

| File | Role |
|---|---|
| `daemon/filetransferd.py` | The daemon. An asyncio program holding the job table, queue, scheduler, subprocess supervision and the Unix socket server. |
| `daemon/ft_common.py` | Constants and helpers shared by daemon and CLI: socket and state paths, size limits, `is_remote_spec`, `is_gvfs_dest`, `peer_uid`. |
| `daemon/archive.py` | Pure helpers for compress and extract jobs: archive type detection, argv construction, progress tracker. |
| `daemon/ftctl.py` | CLI client. Also the only interface the QML panel uses. |
| `systemd/filetransferd.service.in` | Template for the `systemd --user` unit. `install.sh` substitutes `__EXEC_PATH__` with the checkout's `daemon/filetransferd.py`. |
| `Service.qml`, `Model.js`, `Panel.qml`, `TransferIcon.qml`, `manifest.json` | The Quickshell bar widget and popup. |
| `integration/send-to-transfer-manager.sh` | File manager hook: asks for a destination with `zenity`, then calls `~/.local/bin/ftctl enqueue`. |

### Daemon

`filetransferd.py` runs one `TransferDaemon` instance. At startup `amain()`
opens the log, loads the persisted queue (`_load`), schedules whatever is
queued, removes any stale socket file, binds the Unix socket, sets it to mode
0600 and waits for SIGTERM or SIGINT. On a signal it calls `shutdown()`
(SIGCONT then SIGTERM to every job process group, then a final queue save)
and removes the socket.

State locations come from `ft_common.py`:

| Item | Path |
|---|---|
| Socket | `$XDG_RUNTIME_DIR/filetransferd/ctl.sock` |
| Queue | `$XDG_STATE_HOME/filetransferd/queue.json` (default `~/.local/state`) |
| Log | `$XDG_STATE_HOME/filetransferd/daemon.log` |

`runtime_dir()` raises if `XDG_RUNTIME_DIR` is unset. Both directories are
created 0700.

### ftctl

Subcommands: `list`, `ping`, `clear`, `enqueue`, `pause`, `resume`,
`cancel`, `reorder`. `enqueue` takes one of `--copy` (default), `--move`,
`--compress`, `--extract`, then `dest`, then one or more `sources`. For
`--compress`, `dest` is the new archive path. For `--extract`, `dest` is the
target folder and the single source is the archive.

Each invocation opens the socket, sends one request, reads one reply and
exits. `ensure_daemon()` first tries to connect (0.5 s timeout). If that
fails it runs `/usr/bin/systemctl --user start filetransferd.service` and
retries for up to 3 seconds. `ping` does not start the daemon. `list`
always prints a JSON object with a `jobs` key, even when the daemon is
unreachable.

### Quickshell panel

`Service.qml` runs `ftctl list` through a `Process` on a timer and parses
the output with `Model.parseListOutput`. The interval is
`pollIntervalSec` (setting, default 2, range 1 to 30) while any job is
queued, running or paused, and five times longer when idle. Pause, resume,
cancel, reorder and clear run as `ftctl` subprocesses, one at a time, and
trigger a refresh on exit. `Model.js` holds the formatting and state
helpers (`statusLabel`, `percentFor`, `activeCount`, `hasError` and so on).
The panel never opens the socket itself.

## Job lifecycle

A `Job` has these fields (serialised by `to_dict`): `id` (uuid4 hex),
`mode`, `sources`, `dest`, `state`, `bytesDone`, `bytesTotal`, `speedBps`,
`etaSec`, `currentFile`, `error`, `createdAt`, `startedAt`, `finishedAt`.

Modes: `copy`, `move`, `compress`, `extract`. States: `queued`, `running`,
`paused`, `done`, `error`, `cancelled`.

```
enqueue -> queued -> running -> done
                       |   \--> error
                       |
                       +-> paused -> running (slot free) or queued (no slot)

cancel from queued, running or paused -> cancelled
```

- **Enqueue** validates the request (below), stores the job with the
  destination resolved (`os.path.realpath` for local copy and move targets,
  trailing slash stripped for archive jobs, remote specs left as given),
  appends it to `queue_order`, saves the queue synchronously and calls
  `_schedule`.
- **Schedule** starts jobs from the front of `queue_order` while fewer than
  `MAX_CONCURRENT` are running. A job whose local sources have vanished goes
  straight to `error` with `source no longer exists: <path>`. A queued job
  that still has a live (SIGSTOPped) process in `procs` is resumed with
  SIGCONT instead of started again.
- **Pause** sends SIGSTOP to the job's process group and frees the slot.
- **Resume** sends SIGCONT and returns the job to `running` if a slot is
  free. Otherwise the job is put at the front of the queue as `queued`.
- **Cancel** removes the job from the queue, marks it `cancelled`, then sends
  SIGCONT and SIGTERM to the process group and waits up to
  `GRACE_KILL_SEC` (5 s) before SIGKILL.
- **Finish** (`_finish_job`) marks `done` on exit code 0, otherwise `error`
  with the last three stderr lines (or `<tool> exited with code N`), capped
  at 2000 characters. A finished `move` removes now-empty local source
  directories. A `compress` job that did not end `done` has its archive file
  deleted.
- **History** keeps at most `MAX_HISTORY` (200) finished jobs, oldest
  dropped first. `clear_finished` drops all of them.
- **Reload** (`_load`): jobs persisted as `running` or `paused` come back as
  `queued` with `currentFile` cleared, since their processes died with the
  old daemon. Entries that fail `Job.from_dict` shape checks are skipped.

`list` returns jobs in this order: running, queued (queue order), paused,
then finished jobs newest first.

## Queue and concurrency

`MAX_CONCURRENT` is read from `FILETRANSFERD_MAX_CONCURRENT`, default 1,
clamped to 1 through 4. `MAX_QUEUED_JOBS` is 500 (queued plus running plus
paused) and `MAX_SOURCES` is 10000 per job. All state changes happen under
one `asyncio.Lock`.

Persistence is a JSON snapshot `{"jobs": [...]}`. Enqueue and shutdown
wait for the write. Pause, resume, cancel, reorder, schedule and finish use
`_save_nowait`, which runs the write in a worker thread without making the
client wait. Writes are serialised by a second lock and go through
`tempfile.mkstemp` in the state directory, `fsync`, then `os.replace`.

## IPC socket protocol

Newline-delimited JSON, one request and one reply per connection.

Request: `{"cmd": "<name>", "args": {...}}`. Reply: an object with `ok`
(bool) and either `error` (string) or command specific fields. The request
line is limited to `MAX_LINE_BYTES` (2 MiB). A malformed request gets
`{"ok": false, "error": "bad request: ..."}`. An unknown command gets
`{"ok": false, "error": "unknown command"}`.

| `cmd` | `args` | Success reply |
|---|---|---|
| `ping` | none | `{"ok": true, "pid": <int>}` |
| `list` | none | `{"ok": true, "jobs": [...], "maxConcurrent": <int>}` |
| `enqueue` | `mode` (default `copy`), `sources` (list), `dest` | `{"ok": true, "id": "<job id>"}` |
| `pause` | `id` | `{"ok": true}` (error `job is not running`) |
| `resume` | `id` | `{"ok": true}` (error `job is not paused`) |
| `cancel` | `id` | `{"ok": true}` (errors `unknown job`, `job already finished`) |
| `reorder` | `id`, `position` (int) | `{"ok": true}` (errors `job is not queued`, `position must be an integer`) |
| `clear_finished` | none | `{"ok": true}` |

`reorder` clamps `position` into the queue range.

### Enqueue validation

`_validate_enqueue` checks, in order: mode is one of the four, `sources` is a
non-empty list of at most 10000 entries, `dest` is a non-empty string, the
queue is not full. Then:

- **copy and move**: each source is a non-empty string without NUL, and
  either a remote spec or an existing local path (`os.path.lexists`).
  Remote to remote is rejected. A local destination must resolve to an
  existing directory. A remote destination is not checked.
- **compress and extract** (`_validate_archive`): all paths absolute and
  local. Compress needs a supported extension, all sources in one parent
  directory, existing sources, a destination that does not exist yet and an
  existing parent folder. Extract needs exactly one existing, supported
  archive and a destination that is either absent or a directory, with an
  existing parent.

## rsync invocation

`TransferDaemon.build_rsync_args(sources, dest, mode)` is a pure function
that returns the argv. The job runs with
`asyncio.create_subprocess_exec(*args, stdout=PIPE, stderr=PIPE,
start_new_session=True)`, so each job is its own process group.

Default (local and remote targets):

```
rsync -a --info=progress2,name1 --no-inc-recursive
      --partial --partial-dir=.rsync-partial
```

gvfs destination (`ft_common.is_gvfs_dest(dest)` true):

```
rsync -r --inplace --no-perms --no-owner --no-group --no-times
      --chmod=F600,D700 --info=progress2,name1 --no-inc-recursive
```

The gvfs branch exists because gvfs FUSE mounts (an MTP phone, for example)
cannot create a temporary file and rename it, and cannot set permissions,
times or ownership. `--inplace` writes directly to the final name, the
`--no-*` flags skip metadata, and `--chmod=F600,D700` makes rsync expect the
modes gvfs reports so it does not exit 23 over permissions. There is no
`--partial-dir`.

`is_gvfs_dest` returns false for empty paths and remote specs. Otherwise it
matches the path as given and then its `realpath` against two patterns: a
path containing `mtp:host=`, or a path of the form
`/run/user/<uid>/gvfs/...`. Only the destination is inspected, not the
sources.

After the base flags the builder appends, in order:

1. For any job where the destination or a source is a remote spec:
   `-e "ssh -o ConnectTimeout=10"`.
2. For `move`: `--remove-source-files`.
3. `--`, then the sources, then the destination with a single trailing `/`.

`ft_common.is_remote_spec` follows rsync's `[user@]host:path` heuristic
(regex `^(?:[^@/\s]+@)?[^/\s:]+:(?!//).+`) and excludes `rsync://` URLs.

### Output parsing

`_run_rsync` reads stdout in 64 KiB chunks and splits on both `\r` and
`\n`, because `--info=progress2` redraws one line with carriage returns.
Each segment goes through `_apply_progress`. Lines matching `PROGRESS_RE`
set `bytesDone`, `bytesTotal` (derived from the percentage), `speedBps` and
`etaSec`. Other lines, except rsync summary lines and lines containing `%`,
become `currentFile` (clipped to 400 characters). stderr is read line by
line and the last 20 lines are kept for the error message. See
[Known Gaps](known-gaps.md) for a limit of this parser.

## Compress and extract jobs

Both run through `_run_archive` using helpers in `archive.py`. Tools are
resolved to absolute paths with `shutil.which` (`tar`, `zip`, `unzip`,
and `stdbuf` for line buffering of zip tools).

Supported names (`archive_kind`): `.zip`, `.tar`, `.tar.gz`, `.tgz`,
`.tar.xz`, `.txz`, `.tar.zst`, `.tar.bz2`, `.tbz2`.

| Job | Command shape | Progress |
|---|---|---|
| compress tar | `tar -c <flags> -v -f <archive> -C <parent> -- <names>` | Total from `tree_size` of the sources. Finished members add their size, the member being read adds its offset from `/proc/<pid>/fdinfo`. |
| compress zip | `zip -r <archive> -- <names>` (run from the parent directory) | Same tracker, parsing `adding:` lines. |
| extract tar | `tar -x <flags> --skip-old-files --no-same-owner -C <dest> -f -` | The daemon feeds the archive on stdin in 256 KiB chunks. Bytes fed over archive size. |
| extract zip | `unzip -n -d <dest> <archive>` | Total from the central directory (`zip_member_sizes`). Parses `inflating:`, `extracting:`, `linking:` lines. |

A `tick` task updates speed and ETA every 0.5 s. On exit code 0 `bytesDone`
is raised to `bytesTotal`. Extract creates the destination folder with
`os.makedirs(exist_ok=True)` before starting. A missing tool or a bad zip
raises `JobStartError` and the job ends in `error`.
