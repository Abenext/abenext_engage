"""The voice service starts again after a crash but never replaces a running one."""
import socket
import tempfile
import unittest
from pathlib import Path
from abenext_engage.live_control import clear_stale


class ControlSocket(unittest.TestCase):
    def test_stale_running_and_foreign_files(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "control.sock"
            self.assertFalse(clear_stale(path))
            server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            server.bind(str(path))
            server.listen(1)
            with self.assertRaises(RuntimeError):
                clear_stale(path)
            self.assertTrue(path.exists())
            server.close()
            self.assertTrue(clear_stale(path))
            self.assertFalse(path.exists())
            path.write_text("not a socket")
            with self.assertRaises(PermissionError):
                clear_stale(path)
            self.assertTrue(path.exists())


if __name__ == "__main__":
    unittest.main()
