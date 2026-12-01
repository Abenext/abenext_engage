import unittest
from abenext_engage.e5_policy import validate_plan, date_range, report_group, REPORTS


class E5Tests(unittest.TestCase):
    def setUp(self):
        self.plan={"plan_name":"Test scenario","voice_minutes":"1000","chat_exchanges":"200",
                   "currency_code":"USD","monthly_price":"12.3456","status":"Draft"}

    def test_plan_values(self):
        result=validate_plan(self.plan)
        self.assertEqual(result["voice_minutes"],1000)
        self.assertEqual(result["monthly_price"],"12.3456")

    def test_reject_activation_and_invalid_numbers(self):
        for change in ({"status":"Active"},{"monthly_price":"-1"},{"monthly_price":"1e6"},
                       {"voice_minutes":-1},{"currency_code":"usd"},{"license":"active"}):
            with self.assertRaises(ValueError):
                validate_plan({**self.plan,**change})

    def test_inclusive_dates(self):
        self.assertEqual(date_range("2026-12-01","2026-12-31"),
                         ("2026-12-01 00:00:00","2027-01-01 00:00:00"))
        for a,b in (("2026-12-02","2026-12-01"),("2025-01-01","2026-12-01"),("2026-02-30","2026-03-01")):
            with self.assertRaises(ValueError):
                date_range(a,b)

    def test_aggregate_filters_and_no_proof_log(self):
        calls=[]
        def count(dt,filters):
            calls.append((dt,filters))
            return 2 if len(filters)==2 else 1
        result=report_group(count,"ABX Engage Follow Up","status",("Pending","Completed"),"a","b")
        self.assertEqual(result,{"total":2,"breakdown":{"Pending":1,"Completed":1}})
        self.assertEqual(calls[1][1],[["creation",">=","a"],["creation","<","b"],["status","=","Pending"]])
        self.assertNotIn("ABX Engage Call Log",[item[1] for item in REPORTS])
