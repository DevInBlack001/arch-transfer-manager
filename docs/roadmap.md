# Roadmap

The repository contains no TODO markers, planned-feature lists or roadmap
section in the README or CHANGELOG. This page therefore lists only what the
existing files support.

## Pending release

- The gvfs (MTP) rsync branch is recorded under `[Unreleased]` in
  [CHANGELOG](../CHANGELOG.md). The released version in `version.json` and
  `manifest.json` is 1.2.0.

## Open items

Gaps documented in [Known Gaps](known-gaps.md) are the only recorded
candidates for future work: the rsync progress parser that does not match
rsync 3.5.1 output, and the restart-from-zero behaviour for gvfs and archive
jobs.

## Explicit non-goals in the repo

- Remote to remote transfers are rejected at enqueue
  (`filetransferd.py`, `_validate_enqueue`).
- `rsync://` daemon-protocol URLs are out of scope
  (`ft_common.py`, `_REMOTE_SPEC_RE` comment).
- The daemon does not store or manage SSH credentials (README, CHANGELOG
  1.1.0).
