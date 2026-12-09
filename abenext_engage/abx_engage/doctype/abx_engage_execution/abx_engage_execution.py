import re
import frappe
from frappe.model.document import Document
from abenext_engage.execution_policy import LIVE_MODE, MODE, utc


class ABXEngageExecution(Document):
    def validate(self):
        if self.mode==MODE and self.flags.engage_simulation_write:
            return
        if self.mode==LIVE_MODE and self.flags.engage_callback_write:
            if (self.action_type!="Callback" or
                any(not re.fullmatch(r"[0-9a-f]{64}",str(self.get(k) or "")) for k in ("approval_digest","approved_route_digest"))):
                frappe.throw("Exact approved callback required")
            utc(self.approval_until)
            return
        frappe.throw("Execution records require the authorized internal writer")
