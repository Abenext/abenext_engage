import tempfile
import unittest
from pathlib import Path
from abenext_engage.announcement_draft_storage import read_cipher,store_cipher,LIMIT

class AnnouncementStorageTests(unittest.TestCase):
    def test_unicode_cipher_capacity_and_replacement(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"draft.enc"
            for value in ("A"*9000,"B"*LIMIT):
                store_cipher(path,value)
                self.assertEqual(read_cipher(path),value)
                self.assertEqual(path.stat().st_mode&0o777,0o600)
            with self.assertRaises(ValueError):store_cipher(path,"C"*(LIMIT+1))
            self.assertEqual(read_cipher(path),"B"*LIMIT)
    def test_unsafe_existing_file_not_replaced(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"draft.enc";path.write_text("original");path.chmod(0o644)
            with self.assertRaises(ValueError):store_cipher(path,"new")
            self.assertEqual(path.read_text(),"original")
            link=Path(tmp)/"link.enc";link.symlink_to(path)
            with self.assertRaises(OSError):store_cipher(link,"new")
            self.assertTrue(link.is_symlink())
