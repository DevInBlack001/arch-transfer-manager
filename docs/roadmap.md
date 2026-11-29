# Roadmap

The repository contains no TODO markers, planned-feature lists or roadmap
section in the README or CHANGELOG. This page therefore lists only what the
existing files support.

## Released

- 1.2.1 carries the gvfs (MTP) rsync branch and the rsync 3.5.1 progress
  parser fix. See [CHANGELOG](../CHANGELOG.md).

## Open items

Gaps documented in [Known Gaps](known-gaps.md) are the only recorded
candidates for future work, such as the restart-from-zero behaviour for gvfs
and archive jobs.

## Explicit non-goals in the repo

- Remote to remote transfers are rejected at enqueue
  (`filetransferd.py`, `_validate_enqueue`).
- `rsync://` daemon-protocol URLs are out of scope
  (`ft_common.py`, `_REMOTE_SPEC_RE` comment).
- The daemon does not store or manage SSH credentials (README, CHANGELOG
  1.1.0).
