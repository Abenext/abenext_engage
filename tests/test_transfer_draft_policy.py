import unittest
from abenext_engage.transfer_draft_policy import defaults,validate

class TransferDraftTests(unittest.TestCase):
    def test_disabled_default(self):
        self.assertEqual(validate(defaults()),defaults())
    def test_mobile_only_and_mixed(self):
        d=defaults()
        d.update(enabled=True,destinations=[{"kind":"mobile","label":"Support","destination":"+12025550101"}])
        self.assertEqual(validate(d),d)
        d["destinations"].append({"kind":"3cx","label":"Sales","destination":"sales-101"})
        d["strategy"]="simultaneous"
        self.assertEqual(validate(d),d)
    def test_reject_unsafe_and_invalid(self):
        for patch in ({"enabled":True},{"ring_timeout":True},{"failed_attempts":0},{"strategy":"unknown"},{"authorized":True}):
            with self.assertRaises(ValueError):validate({**defaults(),**patch})
        for kind,dest in (("mobile","123"),("sip","sip:user@host"),("3cx","http://host")):
            with self.assertRaises(ValueError):
                validate({**defaults(),"destinations":[{"kind":kind,"label":"Desk","destination":dest}]})
    def test_duplicates(self):
        row={"kind":"mobile","label":"Desk","destination":"+12025550101"}
        with self.assertRaises(ValueError):
            validate({**defaults(),"destinations":[row,{**row,"kind":"landline"}]})
