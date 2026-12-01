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


    def on_trash(self):
        from abenext_engage.provider_credentials import private_dir
        from abenext_engage.provider_delete_policy import credentials_present
        if self.status != "Draft":
            frappe.throw("Only draft provider connections can be deleted")
        if credentials_present(private_dir(), self.name):
            frappe.throw("Remove stored credentials before deleting this connection")
        if frappe.db.exists("DocType", "ABX Engage Agent") and frappe.db.exists("ABX Engage Agent", {"provider_connection": self.name}):
            frappe.throw("Unlink this connection from its AI agents before deleting")
