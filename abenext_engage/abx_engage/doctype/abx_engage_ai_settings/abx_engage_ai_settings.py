import frappe
from frappe.model.document import Document
from abenext_engage.ai_policy import FIELDS
from abenext_engage.ai_provider_policy import validate_preference


class ABXEngageAISettings(Document):
    def validate(self):
        try:
            self.update(validate_preference({k:self.get(k) for k in FIELDS}))
        except ValueError as exc:
            frappe.throw(str(exc))
