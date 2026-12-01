import frappe
from frappe.model.document import Document
from abenext_engage.e2_policy import SPECS, validate_record
from abenext_engage.e2_api import validate_links


class ABXEngageContact(Document):
    def validate(self):
        try:
            values = validate_record("contacts", {f: self.get(f) for f in SPECS["contacts"]["fields"]})
            validate_links("contacts", values)
        except ValueError as exc:
            frappe.throw(str(exc))
        self.update(values)
