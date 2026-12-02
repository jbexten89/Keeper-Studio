import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from keeperstudio import shootfile as SF


class BackupKeepTest(unittest.TestCase):
    """Every copy from the last two days, then one a day for 30 days."""

    def test_prune_days(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            day = lambda n: time.strftime("%Y-%m-%d", time.localtime(time.time() - n * 86400))  # noqa: E731
            names = []
            for n in (0, 1, 5, 40):
                for hhmm in ("0900", "1200", "1700"):
                    names.append(f"orders-{day(n)}-{hhmm}00-auto.sqlite3")
            names.append(f"orders-{day(40)}-before-restore.sqlite3")
            for x in names:
                (d / x).write_text("x")
            SF._prune_days(d)
            left = sorted(p.name for p in d.iterdir())
            self.assertEqual(sum(1 for x in left if day(0) in x), 3)            # today: all kept
            self.assertEqual(sum(1 for x in left if day(1) in x), 3)            # yesterday: all kept
            self.assertEqual([x for x in left if day(5) in x], [f"orders-{day(5)}-170000-auto.sqlite3"])  # the day's newest
            self.assertEqual([x for x in left if day(40) in x], [f"orders-{day(40)}-before-restore.sqlite3"])  # too old, but a restore point stays

    def test_backup_soon_runs_once_for_many_changes(self):
        calls = []
        with mock.patch.object(SF, "AUTO_DELAY", 0.05), mock.patch.object(SF, "backup_now", lambda book, kind: calls.append(kind)):
            SF._soon["timer"] = None
            for _ in range(5):
                SF.backup_soon(object())
            time.sleep(0.3)
        self.assertEqual(calls, ["auto"])


if __name__ == "__main__":
    unittest.main()
