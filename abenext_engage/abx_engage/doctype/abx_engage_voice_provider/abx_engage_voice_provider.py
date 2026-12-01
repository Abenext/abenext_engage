import frappe
from frappe.model.document import Document
from abenext_engage.provider_policy import validate_provider


class ABXEngageVoiceProvider(Document):
    def validate(self):
        from abenext_engage.provider_api import INPUT_FIELDS
        try:
            self.update(validate_provider(**{key: self.get(key) for key in INPUT_FIELDS}))
        except ValueError as exc:
            frappe.throw(str(exc))
