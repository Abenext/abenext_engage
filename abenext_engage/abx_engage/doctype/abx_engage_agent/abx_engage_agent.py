import frappe
from frappe.model.document import Document
from abenext_engage.agent_policy import validate_draft


class ABXEngageAgent(Document):
    def validate(self):
        try:
            values = validate_draft(self.agent_name, self.language, self.greeting, self.instructions,
                                    self.voice_country, self.custom_country, self.voice_provider, self.custom_provider)
        except ValueError as exc:
            frappe.throw(str(exc))
        self.update(values)
