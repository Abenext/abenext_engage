import frappe
from frappe.model.document import Document
from abenext_engage.e6_policy import SETTINGS_FIELDS, validate_settings
from abenext_engage.licensing_credentials import FIELD as LICENSING_SECRET


class ABXEngageSettings(Document):
    def validate(self):
        # Frappe deletes a stored Password when the form value is empty, and the
        # hidden signing secret is never loaded into the form. Only
        # licensing_credentials may write or remove it.
        self.flags.ignore_save_passwords=[LICENSING_SECRET]
        try:
            self.update(validate_settings({key:self.get(key) for key in SETTINGS_FIELDS}))
        except ValueError as exc:
            frappe.throw(str(exc))
