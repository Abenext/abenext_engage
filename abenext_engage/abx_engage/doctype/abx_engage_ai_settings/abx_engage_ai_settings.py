import frappe
from frappe.model.document import Document
from abenext_engage.ai_policy import FIELDS, validate_settings


class ABXEngageAISettings(Document):
    def validate(self):
        try:
            self.update(validate_settings({k:self.get(k) for k in FIELDS}))
        except ValueError as exc:
            frappe.throw(str(exc))
