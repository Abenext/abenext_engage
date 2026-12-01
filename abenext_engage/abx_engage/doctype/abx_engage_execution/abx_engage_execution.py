import frappe
from frappe.model.document import Document


class ABXEngageExecution(Document):
    def validate(self):
        if not self.flags.engage_simulation_write or self.mode != "Simulation only":
            frappe.throw("Execution records are internal simulation records")
