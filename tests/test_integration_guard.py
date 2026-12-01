import importlib
import sys
import types
import unittest
from unittest.mock import patch


class IntegrationGuardTests(unittest.TestCase):
    def test_guard(self):
        # Import only the guard with a tiny mock; no real database in offline CI.
        module=types.ModuleType("frappe")
        module.whitelist=lambda **kwargs: lambda fn:fn
        with patch.dict(sys.modules,{"frappe":module}):
            m=importlib.import_module("abenext_engage.integration_check")
            args=["engage-test.local",["frappe","abenext_engage"],"Administrator",0,m.CONFIRMATION]
            m.guard(*args)
            for index,invalid in ((0,"abenext.com"),(1,["frappe","erpnext","abenext_engage"]),(2,"Guest"),(3,1),(4,None)):
                copy=list(args);copy[index]=invalid
                with self.assertRaises(RuntimeError):
                    m.guard(*copy)
