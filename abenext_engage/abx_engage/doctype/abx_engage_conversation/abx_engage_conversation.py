import frappe
from frappe.model.document import Document


class ABXEngageConversation(Document):
    def validate(self):
        if not self.is_new():
            frappe.throw("Conversation evidence is immutable")
        offline=self.mode=="Offline retrieval" and self.flags.engage_offline_exchange
        ai=self.mode=="AI test" and self.flags.engage_ai_exchange
        if not (offline or ai):
            frappe.throw("Conversation evidence is created only by its authorized chat service")
