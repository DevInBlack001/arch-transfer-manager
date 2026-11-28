# Known Gaps

Limitations confirmed by reading the code or running it. See
[Roadmap](roadmap.md) for planned work.

**rsync copies show no byte progress with rsync 3.5.1.** `PROGRESS_RE` in
`daemon/filetransferd.py` expects lines like `32,768  0%  1.2MB/s  0:00:00`.
rsync 3.5.1, the version installed on the development machine, prints sizes
and rates with a `B` suffix (`20,000,000B 100% 623,976,000B/s 0:00:00 ...`).
That line does not match the regex (checked directly), so `_apply_progress`
never updates the job. Copy and move jobs therefore report `bytesDone` 0,
`bytesTotal` -1, no speed and no ETA, and the panel shows no percentage
(`Model.percentFor` returns -1). Job state, `currentFile` and completion are
unaffected. Compress and extract jobs use their own tracker and are not
affected. The fix is to loosen the regex to accept the optional `B` suffix.

**Interrupted copies to gvfs (MTP) restart from zero.** The gvfs branch of
`build_rsync_args` uses `--inplace` and has no `--partial-dir`, as noted in
the CHANGELOG. If the daemon restarts, the phone disconnects or the job is
cancelled and re-queued, the file is rewritten from the beginning. Cancel
also leaves whatever was written in place on the phone.

**The README overstates resume for archive and gvfs jobs.** The README says
anything mid-transfer resumes where it left off after a daemon restart.
That holds for rsync copies with `--partial-dir`. After a restart a
`running` or `paused` job reloads as `queued` and starts a new process
(`_load`). Compress and extract jobs start over, and so do gvfs copies.

**Only the destination decides the gvfs branch.** `build_rsync_args` calls
`is_gvfs_dest(dest)` and ignores the sources. A destination is recognised
only by the `mtp:host=` text or the `/run/user/<uid>/gvfs/` prefix, on the
path as given or its realpath. Other FUSE mounts with the same limits get
the default flags.

**Remote destinations are not validated at enqueue.** For a remote spec,
`_validate_enqueue` only checks the syntax. A wrong host or path is found
when rsync runs and the job ends in `error` with the SSH or rsync message.

**Remote hosts need prior setup.** The daemon has no terminal.
Host-key confirmation and passwords need a graphical `SSH_ASKPASS` helper
and the unit's `PassEnvironment` values. After a session restart the
daemon's copy of that environment can be stale until re-imported
(documented in the README).

**Compress failure handling deletes the destination path.** `_finish_job`
unlinks `job.dest` for any compress job that did not finish `done`. The
validation refuses existing destinations at enqueue, but another process
could create a file at that path before the job ends, and it would be
removed on failure.

**Test coverage is thin around the daemon core.** See
[Testing](testing.md#what-is-not-covered).
