# Security

This document lists what the code does today. The daemon is a per-user
service with no network listener of its own.

## Subprocesses

- Every subprocess is started with `asyncio.create_subprocess_exec` and an
  argv list. No shell is involved and no command line is built by string
  concatenation (`filetransferd.py`, `archive.py`).
- User supplied paths come after a `--` separator for `rsync`, `tar` and
  `zip` (`build_rsync_args`, `build_compress`). `unzip` receives its
  archive and destination as the final option arguments (`-n -d <dest>
  <archive>`) without a `--`.
- The archive tools (`tar`, `zip`, `unzip`, `stdbuf`) are resolved with
  `shutil.which` to an absolute path before use. `rsync` is invoked by bare
  name `rsync` and found through the daemon's `PATH`.
- `ftctl` starts the daemon through `/usr/bin/systemctl` by absolute path.
- Each job runs in its own session (`start_new_session=True`), so pause and
  cancel signal the whole process group and never the daemon.
- The service unit sets `NoNewPrivileges=true`, `Nice=10` and an
  I/O scheduling class of best-effort priority 7.

## Socket and local access

- The socket lives at `$XDG_RUNTIME_DIR/filetransferd/ctl.sock`. The
  directory is created and forced to mode 0700, and the socket file is set
  to 0600. If `XDG_RUNTIME_DIR` is unset the daemon refuses to start rather
  than fall back to a shared `/tmp` path.
- `handle_client` checks the peer with `SO_PEERCRED` and closes the
  connection unless the peer uid equals the daemon's uid. If the credential
  cannot be read the connection is also closed.
- A request is one line, limited to 2 MiB (`MAX_LINE_BYTES`). Requests that
  fail to parse return an error object and do not stop the daemon.
- The client (`ftctl`) also caps the reply it will read at the same size.

## Path handling

- Copy and move sources must be non-empty strings without NUL bytes and,
  when local, must exist. Local destinations are resolved with
  `os.path.realpath` and must be directories.
- Archive jobs accept only absolute local paths without NUL bytes.
  Compress refuses to overwrite an existing destination. Extract uses
  `tar --skip-old-files --no-same-owner` and `unzip -n`, so existing files
  are not overwritten and archived ownership is not applied (for tar).
- Queue size limits: 10000 sources per job, 500 active jobs.
- `tree_size` does not follow symlinks and stops after 5,000,000 files.
  `zip_member_sizes` stops after 5,000,000 entries.

## SSH and credentials

- Remote transfers use rsync's `-e "ssh -o ConnectTimeout=10"`. The daemon
  stores no keys, passwords or host fingerprints and passes none on the
  command line. Authentication and host trust are whatever the user's SSH
  configuration provides.
- `BatchMode` is not set. The job has no controlling terminal, so OpenSSH
  sends prompts to `$SSH_ASKPASS`. The unit passes `DISPLAY`,
  `WAYLAND_DISPLAY` and `SSH_ASKPASS` through (`PassEnvironment`), and
  `install.sh` runs `systemctl --user import-environment` for them. Without
  an askpass helper a password-only host fails with the SSH error recorded in
  the job.
- Remote to remote jobs are rejected at enqueue. `rsync://` daemon URLs are
  not treated as remote specs.
- `PrivateTmp` is intentionally absent from the unit (see the comment in
  `systemd/filetransferd.service.in`): it broke OpenSSH's ownership check on
  `/etc/ssh/ssh_config.d`.

## State files

- The state directory is created 0700. The log file is chmod 0600.
- The queue is written with `tempfile.mkstemp` (unpredictable name, created
  O_EXCL and 0600), `fsync`, then `os.replace`.
- The queue is read with `O_NOFOLLOW`, checked to be a regular file, capped
  at 64 MiB, and each entry is shape-checked in `Job.from_dict`. Bad entries
  are skipped and an oversized or non-object file is ignored.
- Error text stored on a job is capped at 2000 characters and
  `currentFile` at 400.

## Panel and file manager hook

- `Service.qml` runs `ftctl` with an argument array and never builds a shell
  string.
- `integration/send-to-transfer-manager.sh` runs with `set -euo pipefail`,
  quotes its arrays, and passes `--` before the selected paths.
