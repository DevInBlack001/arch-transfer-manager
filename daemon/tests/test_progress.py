import os
import sys
import types
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import filetransferd


def _job():
    return types.SimpleNamespace(bytes_done=0, bytes_total=-1, speed_bps=0.0, eta_sec=-1, current_file="")


def _apply(line):
    job = _job()
    filetransferd.TransferDaemon._apply_progress(None, job, line)
    return job


# Lines captured from real rsync 3.5.1 (--info=progress2,name1 --no-inc-recursive).
START = "         32,768B   0%       0B/s    0:00:00  "
MID = "     21,463,040B  42% 20,527,080B/s    0:00:01  "
DONE = "     50,000,000B 100% 20,871,859B/s    0:00:02 (xfr#1, to-chk=0/1)"


class ProgressTests(unittest.TestCase):
    def test_mid_transfer(self):
        job = _apply(MID)
        self.assertEqual(job.bytes_done, 21463040)
        self.assertEqual(job.bytes_total, 21463040 * 100 // 42)
        self.assertEqual(job.speed_bps, 20527080.0)
        self.assertEqual(job.eta_sec, 1)

    def test_done_line_with_tail(self):
        job = _apply(DONE)
        self.assertEqual(job.bytes_done, 50000000)
        self.assertEqual(job.bytes_total, 50000000)
        self.assertEqual(job.speed_bps, 20871859.0)

    def test_zero_percent_keeps_total_unknown(self):
        job = _apply(START)
        self.assertEqual(job.bytes_done, 32768)
        self.assertEqual(job.bytes_total, -1)

    def test_old_format_without_b_and_unit_rates(self):
        job = _apply("  1,048,576  50%  1.50MB/s  0:00:01")
        self.assertEqual(job.bytes_done, 1048576)
        self.assertEqual(job.bytes_total, 2097152)
        self.assertEqual(job.speed_bps, 1.5 * 1024 ** 2)

    def test_k_suffix_counts(self):
        job = _apply("  512K  10% 100kB/s 0:01:00")
        self.assertEqual(job.bytes_done, 512 * 1024)
        self.assertEqual(job.speed_bps, 100 * 1024.0)

    def test_filename_line_does_not_match(self):
        self.assertIsNone(filetransferd.PROGRESS_RE.match("src50"))
        job = _apply("src50")
        self.assertEqual(job.current_file, "src50")
        self.assertEqual(job.bytes_done, 0)


if __name__ == "__main__":
    unittest.main()
