"""Sanitized evidence only; no data access on mixed or disabled sites."""
from abenext_engage.www.engage import get_context as base_context
from abenext_engage.proof import review

no_cache = 1


def get_context(context):
    context = base_context(context)
    context.e1_summary = review() if context.test_enabled else {}
    return context
