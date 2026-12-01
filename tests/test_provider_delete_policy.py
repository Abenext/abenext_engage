import tempfile
import unittest
from pathlib import Path
from abenext_engage.provider_delete_policy import credentials_present


class ProviderDeleteTests(unittest.TestCase):
    def test_protected_files_block_deletion(self):
        with tempfile.TemporaryDirectory() as folder:
            name="abcdefghij"
            self.assertFalse(credentials_present(folder,name))
            for prefix in ("engage-provider-", "engage-twilio-account-", "engage-common-account-"):
                path=Path(folder)/(prefix+name+".enc")
                path.touch()
                self.assertTrue(credentials_present(folder,name))
                path.unlink()
            path=Path(folder)/("engage-provider-"+name+".enc")
            path.symlink_to("missing")
            self.assertTrue(credentials_present(folder,name))
    def test_invalid_id_rejected(self):
        with self.assertRaises(ValueError):
            credentials_present("/tmp","../unsafe")
