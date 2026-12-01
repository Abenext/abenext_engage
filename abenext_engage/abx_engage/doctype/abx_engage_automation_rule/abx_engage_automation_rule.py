import frappe
from frappe.model.document import Document
from abenext_engage.e3_policy import RULE_FIELDS, validate_rule


class ABXEngageAutomationRule(Document):
    def validate(self):
        try:
            self.update(validate_rule({key: self.get(key) for key in RULE_FIELDS}))
        except ValueError as exc:
            frappe.throw(str(exc))
