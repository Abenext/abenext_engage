"""Allowlisted separate text model; operator selects and validates availability."""
MODELS=("gemini-2.5-flash","gemini-3.8-flash")
def review_model(value):
    if value not in MODELS:
        raise ValueError("Select an operator-approved Gemini text review model")
    return value
