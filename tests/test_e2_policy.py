import unittest
from abenext_engage.e2_policy import validate_record, local_due


class E2PolicyTests(unittest.TestCase):
    def test_contact(self):
        row = validate_record("contacts", {"contact_name":"Test Contact","company_name":"Fictional Co",
                              "reference":"TEST-001","timezone":"Asia/Karachi","status":"Active"})
        self.assertEqual(row["reference"], "TEST-001")
        row["reference"] = "REAL-001"
        self.assertEqual(validate_record("contacts",row)["reference"],"REAL-001")
        with self.assertRaises(ValueError):
            validate_record("contacts",{**row,"reference":"<script>"})

    def test_connect_contact_does_not_duplicate_mobile(self):
        values={"contact_name":"Customer","reference":"CONNECT-"+"a"*64,"timezone":"Asia/Karachi","status":"Active"}
        self.assertEqual(validate_record("contacts",values)["mobile_number"],"")
        with self.assertRaises(ValueError):
            validate_record("contacts",{**values,"mobile_number":"+923001234567"})

    def test_contact_mobile_number(self):
        values={"contact_name":"Test Contact","reference":"TEST-002",
                "timezone":"Asia/Karachi","status":"Active"}
        self.assertEqual(validate_record("contacts",values)["mobile_number"],"")
        self.assertEqual(validate_record("contacts",{**values,"mobile_number":"+923001234567"})["mobile_number"],"+923001234567")
        for bad in ("03001234567","+92 3001234567","+0123456789","123","abc"):
            with self.assertRaises(ValueError):
                validate_record("contacts",{**values,"mobile_number":bad})
        with self.assertRaises(ValueError):
            validate_record("contacts",{**values,"timezone":"karachi"})

    def test_commitment(self):
        row = validate_record("commitments", {"contact":"abcdef0123","subject":"Test commitment",
                              "due_date":"2026-12-04","due_time":"15:00","timezone":"Asia/Karachi","status":"Pending"})
        self.assertEqual(row["due_time"], "15:00:00")
        self.assertEqual(row["call_review"], "")

    def test_auto_followup_from_pending_commitment(self):
        from abenext_engage.e2_policy import automatic_followup_values
        row={"name":"abcdef0123","contact":"abcdef0124","subject":"Test callback",
             "due_date":"2026-12-12","due_time":"15:00","timezone":"Asia/Karachi","status":"Pending"}
        values=automatic_followup_values(row,"Active")
        self.assertEqual(values["commitment"],row["name"])
        self.assertEqual(values["due_time"],"15:00:00")
        self.assertEqual(values["status"],"Pending")
        for state in ("Fulfilled","Cancelled"):
            self.assertIsNone(automatic_followup_values({**row,"status":state},"Active"))
        self.assertIsNone(automatic_followup_values(row,"Inactive"))
        reviewed={**row,"call_review":"abcdef0125"}
        self.assertIsNone(automatic_followup_values(reviewed,"Active","Draft","Follow-up required"))
        self.assertIsNone(automatic_followup_values(reviewed,"Active","Reviewed","Declined"))
        self.assertIsNotNone(automatic_followup_values(reviewed,"Active","Reviewed","Commitment made"))

    def test_unified_followup_review_link(self):
        row=validate_record("followups",{"contact":"abcdef0123","call_review":"abcdef0124",
            "subject":"Agreed callback","due_date":"2026-12-12","due_time":"15:00",
            "timezone":"Asia/Karachi","status":"Pending"})
        self.assertEqual(row["call_review"],"abcdef0124")
        self.assertEqual(row["commitment"],"")

    def test_dst_ambiguity_and_nonexistent(self):
        for date in ("2026-03-08","2026-11-01"):
            with self.assertRaises(ValueError):
                local_due(date, "02:30" if date.endswith("08") else "01:30", "America/New_York")

    def test_extra_fields_and_invalid_link(self):
        with self.assertRaises(ValueError):
            validate_record("contacts", {"phone":"+123456789"})
        with self.assertRaises(ValueError):
            validate_record("followups", {"contact":"../bad"})

    def test_database_time_formats(self):
        import datetime as dt
        from abenext_engage.e2_policy import normalize_time
        for value in (dt.timedelta(hours=9, minutes=30), dt.time(9,30), "9:30:00", "09:30"):
            self.assertEqual(normalize_time(value), "09:30:00")
        for value in (dt.timedelta(days=1), "093000", "09:30:00+00:00", "25:00"):
            with self.assertRaises(ValueError):
                normalize_time(value)
