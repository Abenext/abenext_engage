import unittest
from abenext_engage.e2_policy import validate_record, local_due


class E2PolicyTests(unittest.TestCase):
    def test_contact(self):
        row = validate_record("contacts", {"contact_name":"Test Contact","company_name":"Fictional Co",
                              "reference":"TEST-001","timezone":"Asia/Karachi","status":"Active"})
        self.assertEqual(row["reference"], "TEST-001")
        row["reference"] = "REAL-001"
        with self.assertRaises(ValueError):
            validate_record("contacts", row)

    def test_commitment(self):
        row = validate_record("commitments", {"contact":"abcdef0123","subject":"Test commitment",
                              "due_date":"2026-12-04","due_time":"15:00","timezone":"Asia/Karachi","status":"Pending"})
        self.assertEqual(row["due_time"], "15:00:00")
        self.assertEqual(row["call_review"], "")

    def test_dst_ambiguity_and_nonexistent(self):
        for date in ("2026-03-08","2026-11-01"):
            with self.assertRaises(ValueError):
                local_due(date, "02:30" if date.endswith("08") else "01:30", "America/New_York")

    def test_extra_fields_and_invalid_link(self):
        with self.assertRaises(ValueError):
            validate_record("contacts", {"phone":"+123456789"})
        with self.assertRaises(ValueError):
            validate_record("followups", {"contact":"../bad"})
