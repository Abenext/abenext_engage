import frappe
from frappe.model.document import Document
from abenext_engage.agent_policy import validate_draft
from abenext_engage.agent_connection import resolve_connection


class ABXEngageAgent(Document):
    def validate(self):
        try:
            values = validate_draft(self.agent_name, self.language, self.greeting, self.instructions,
                                    self.voice_country, self.custom_country, self.voice_provider, self.custom_provider)
            values = resolve_connection(self.get("provider_connection"), values)
            from abenext_engage.agent_ai import resolve
            values.update(resolve(self.get("ai_provider") or ""))
        except ValueError as exc:
            frappe.throw(str(exc))
        self.update(values)
