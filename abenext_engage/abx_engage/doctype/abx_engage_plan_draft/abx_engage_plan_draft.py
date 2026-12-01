import frappe
from frappe.model.document import Document
from abenext_engage.e5_policy import PLAN_FIELDS, validate_plan


class ABXEngagePlanDraft(Document):
    def validate(self):
        try:
            self.update(validate_plan({key:self.get(key) for key in PLAN_FIELDS}))
        except ValueError as exc:
            frappe.throw(str(exc))
