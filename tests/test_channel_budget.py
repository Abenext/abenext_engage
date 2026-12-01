import tempfile
import unittest
from abenext_engage.channel_budget import next_ledger,provider_slot,MAX_DAY,MAX_TOTAL

class BudgetTests(unittest.TestCase):
    def test_reservations(self):
        day="2026-12-01"
        ledger=[]
        for i in range(MAX_DAY):
            ledger=next_ledger(ledger,format(i,"032x"),day)
        with self.assertRaises(ValueError):next_ledger(ledger,"f"*32,day)
        with self.assertRaises(ValueError):next_ledger(ledger,"0"*32,"2026-12-02")
        for j in range(1,3):
            for i in range(MAX_DAY):
                ledger=next_ledger(ledger,format(j*MAX_DAY+i,"032x"),"2026-12-0"+str(j+1))
        self.assertEqual(len(ledger),MAX_TOTAL)
        with self.assertRaises(ValueError):next_ledger(ledger,"f"*32,"2026-12-04")
    def test_slots(self):
        with tempfile.TemporaryDirectory() as directory:
            with provider_slot(directory):
                with provider_slot(directory):
                    with self.assertRaises(RuntimeError):
                        with provider_slot(directory):pass
            with provider_slot(directory):pass
