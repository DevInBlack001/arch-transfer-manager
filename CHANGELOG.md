# Changelog

All notable changes to this project are documented here. Format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [1.2.3] - 2026-12-29

### Changed

- The percentage stays visible in the bar while another job has failed (the icon still turns urgent).

## [1.2.2] - 2026-12-29

### Changed

- The bar widget shows the transfer percentage next to the icon, as the bar's own label (the same way the battery percentage appears), instead of inside the icon. The icon and the number are drawn at normal bar size.

### Fixed

- The icon and percentage were scaled down together to a tiny size while a transfer was running, because the text was part of the icon drawing and the bar shrinks the whole drawing to one icon-sized box.

## [1.2.1] - 2026-11-29

### Fixed

- rsync copy and move jobs now report bytes done, percentage, speed and ETA with rsync 3.5.1. Its progress lines carry a `B` suffix on byte counts and rates (`20,000,000B 100% 623,976,000B/s 0:00:00 ...`), which the parser previously rejected. The total is derived from bytes done and the percentage.
- Copies to gvfs mounts (MTP phones under `/run/user/<uid>/gvfs/`) no longer fail with `mkstemp ... Operation not supported`. For these destinations rsync now runs with `-r --inplace --no-perms --no-owner --no-group --no-times --chmod=F600,D700` and without `--partial-dir` (gvfs rejects chmod, so rsync is told to expect the modes gvfs reports). An interrupted copy to such a target restarts from the beginning. Other destinations are unchanged.

## [1.2.0] - 2026-11-15

### Added

- Compress and extract jobs with live progress (bytes, speed, ETA). Queue them with `ftctl enqueue --compress <archive> <items...>` and `ftctl enqueue --extract <folder> <archive>`. Supported: `.zip`, `.tar`, `.tar.gz`, `.tgz`, `.tar.xz`, `.tar.zst`, `.tar.bz2`.
- The panel labels these jobs "Compressing" and "Extracting".
- Extraction never overwrites existing files. A cancelled or failed compress removes its partial archive.

## [1.1.5] - 2026-11-15

### Changed

- The bar widget polls at the configured rate only while a transfer is active, and 5 times slower when idle, so a quiet bar spawns far fewer `ftctl` processes.

## [1.1.4] - 2026-10-15

### Changed

- The bar widget now shows the transfer percentage beside the icon instead
  of overlaid on its corner.
- Run the `filetransferd` service (and so its rsync children) at lower CPU
  and I/O priority (`Nice=10`, best-effort I/O class 7) so heavy transfers
  are less likely to freeze terminals and other interactive work. Re-run
  `update.sh` to regenerate the installed unit.

## [1.1.3] - 2026-09-26

### Changed

- Renamed the repo from `omarchy-transfer-manager` to `arch-transfer-manager`.
- Reflects that the daemon and `ftctl` run on any Arch-based system.
- The Quickshell panel still needs Omarchy specifically.
- Updated all README install/clone URLs to the new repo name.

## [1.1.2] - 2026-09-26

### Changed

- Expanded the README's remote-transfer section with SSH setup steps:
  trusting a host key, adding a default key via ssh-copy-id, wiring a
  custom key file through ~/.ssh/config, and password-only auth via
  SSH_ASKPASS.

## [1.1.1] - 2026-09-26

### Fixed

- Removed `PrivateTmp=true` from the `filetransferd` systemd unit. It put
  the service in its own mount namespace, which remapped root-owned
  files' apparent UID under systemd's user-namespace sandboxing; OpenSSH's
  strict permission check on `/etc/ssh/ssh_config.d/*.conf` then saw a
  "wrong" owner and refused to parse `ssh_config` at all, silently
  breaking every remote transfer before it reached the network. The
  daemon doesn't use `/tmp` (queue state lives under `XDG_STATE_HOME`,
  the socket under `XDG_RUNTIME_DIR`), so this loses no real isolation.

## [1.1.0] - 2026-09-26

### Added

- Remote (SSH) transfers: `ftctl enqueue` now accepts rsync's native
  `[user@]host:/path` syntax for a source or destination, in addition to
  local paths and already-mounted network shares. Authentication and host
  trust remain entirely the system's own SSH's responsibility (agent,
  `~/.ssh/config`, `known_hosts`); the daemon never stores or handles
  credentials. Interactive prompts (password, first-time host-key
  confirmation) surface through the system's `$SSH_ASKPASS` GUI helper,
  since the daemon has no terminal of its own.
- `version.json` at the repo root as the single source of truth for the
  project version, kept in sync with `manifest.json` via
  `scripts/sync-version.sh` (also run automatically by `update.sh`).

## [1.0.0] - 2026-08-29

### Added

- Initial release: `filetransferd` daemon running queued copy/move jobs
  with `rsync`, `ftctl` CLI, and a Quickshell bar panel for Omarchy.
- Pause/resume (via `SIGSTOP`/`SIGCONT`), cancel, reorder, and persisted
  queue state that survives daemon restarts.
- Nautilus/Thunar "send to Transfer Manager" integration.
- Bar icon states themed to the active Omarchy palette (idle, in
  progress, failed).
