"""Bounded UI log reader must retry transient mount faults, never invent input ACKs."""
import errno
import io
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock,patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from observe_retail_stream_replay import read_ui


class StreamUI(unittest.TestCase):
    def path(self):
        path=Mock();path.exists.return_value=True
        return path

    def test_linux_mount_retry(self):
        path=self.path();path.open.side_effect=OSError(61,'No data available')
        with patch.object(errno,'ENODATA',61,create=True):
            self.assertIsNone(read_ui(path))

    def test_permanent_error_propagates(self):
        path=self.path();path.open.side_effect=PermissionError(errno.EACCES,'denied')
        with self.assertRaises(PermissionError):read_ui(path)

    def test_partial_tail_does_not_replace_complete_ack(self):
        path=self.path();path.open.return_value=io.BytesIO(b'UI 12 3 0 5 0 0 0 1 0 2\nUI 13 3')
        self.assertEqual(read_ui(path)['present'],12)

    def test_no_complete_ack(self):
        path=self.path();path.open.return_value=io.BytesIO(b'UI 13 3')
        self.assertIsNone(read_ui(path))


if __name__=='__main__':unittest.main()
