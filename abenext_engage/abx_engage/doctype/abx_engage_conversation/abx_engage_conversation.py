import frappe
from frappe.model.document import Document


class ABXEngageConversation(Document):
    def validate(self):
        if not self.is_new() or not self.flags.engage_offline_exchange:
            frappe.throw("Conversation evidence is immutable and created only by the offline chat service")
