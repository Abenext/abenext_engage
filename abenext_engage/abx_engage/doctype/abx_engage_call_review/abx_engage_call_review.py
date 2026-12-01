import frappe
from frappe.model.document import Document
from abenext_engage.e2_policy import SPECS, validate_record
from abenext_engage.e2_api import validate_links


class ABXEngageCallReview(Document):
    def validate(self):
        try:
            values = validate_record("reviews", {f: self.get(f) for f in SPECS["reviews"]["fields"]})
            validate_links("reviews", values)
        except ValueError as exc:
            frappe.throw(str(exc))
        self.update(values)
