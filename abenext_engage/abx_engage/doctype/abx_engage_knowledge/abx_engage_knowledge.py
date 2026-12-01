import frappe
from frappe.model.document import Document
from abenext_engage.e4_policy import KNOWLEDGE_FIELDS, validate_knowledge


class ABXEngageKnowledge(Document):
    def validate(self):
        try:
            self.update(validate_knowledge({key:self.get(key) for key in KNOWLEDGE_FIELDS}))
        except ValueError as exc:
            frappe.throw(str(exc))
