import frappe
from frappe.model.document import Document
from abenext_engage.e2_policy import SPECS, validate_record
from abenext_engage.e2_api import validate_links


class ABXEngageCommitment(Document):
    def validate(self):
        try:
            values = validate_record("commitments", {f: self.get(f) for f in SPECS["commitments"]["fields"]})
            validate_links("commitments", values)
        except ValueError as exc:
            frappe.throw(str(exc))
        self.update(values)
