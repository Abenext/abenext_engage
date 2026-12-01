import frappe
from frappe.model.document import Document
from abenext_engage.e6_policy import SETTINGS_FIELDS, validate_settings


class ABXEngageSettings(Document):
    def validate(self):
        try:
            self.update(validate_settings({key:self.get(key) for key in SETTINGS_FIELDS}))
        except ValueError as exc:
            frappe.throw(str(exc))
