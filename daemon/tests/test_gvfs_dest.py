#!/usr/bin/env python3
"""Unit tests for gvfs destination detection and rsync arg construction.

Run directly: python3 daemon/tests/test_gvfs_dest.py
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import ft_common  # noqa: E402
import filetransferd  # noqa: E402

PHONE = "/run/user/1000/gvfs/mtp:host=INFINIX_X_1/Internal shared storage/Download"


class IsGvfsDestTests(unittest.TestCase):
    def test_gvfs_paths(self):
        self.assertTrue(ft_common.is_gvfs_dest(PHONE))
        self.assertTrue(ft_common.is_gvfs_dest("/run/user/1000/gvfs/smb-share:server=a,share=b/x"))
        self.assertTrue(ft_common.is_gvfs_dest("/somewhere/mtp:host=abc/Download"))

    def test_non_gvfs_paths(self):
        for p in ["/home/u/Downloads", "/run/user/1000/other/x", "/run/media/u/usb",
                  "/tmp", "", "nas:/mnt/data", "user@nas:/srv/gvfs"]:
            self.assertFalse(ft_common.is_gvfs_dest(p), p)


class BuildRsyncArgsTests(unittest.TestCase):
    build = staticmethod(filetransferd.TransferDaemon.build_rsync_args)

    def test_gvfs_copy(self):
        args = self.build(["/tmp/a"], PHONE, "copy")
        self.assertEqual(args[:11], ["rsync", "-r", "--inplace", "--no-perms", "--no-owner",
                                     "--no-group", "--no-times", "--chmod=F600,D700",
                                     "--info=progress2,name1", "--no-inc-recursive", "--"])
        self.assertNotIn("--partial", args)
        self.assertNotIn("--partial-dir=.rsync-partial", args)
        self.assertNotIn("-a", args)
        self.assertEqual(args[-1], PHONE + "/")

    def test_gvfs_move_keeps_remove_source(self):
        args = self.build(["/tmp/a"], PHONE, "move")
        self.assertIn("--remove-source-files", args)
        self.assertLess(args.index("--remove-source-files"), args.index("--"))

    def test_local_unchanged(self):
        args = self.build(["/tmp/a", "/tmp/b"], "/home/u/dst", "copy")
        self.assertEqual(args, ["rsync", "-a", "--info=progress2,name1", "--no-inc-recursive",
                                "--partial", "--partial-dir=.rsync-partial", "--",
                                "/tmp/a", "/tmp/b", "/home/u/dst/"])

    def test_remote_unchanged(self):
        args = self.build(["/tmp/a"], "host:/srv", "copy")
        self.assertIn("--partial-dir=.rsync-partial", args)
        self.assertIn("-e", args)


if __name__ == "__main__":
    unittest.main()
