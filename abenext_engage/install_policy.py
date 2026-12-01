"""Pure decisions for conservative site encryption bootstrap."""
def decision(existing, key_declared, encrypted_rows, protected_files):
    if existing:
        return "preserve"
    if key_declared:
        return "blocked_invalid_key"
    if type(encrypted_rows) is not int or encrypted_rows != 0 or protected_files is not False:
        return "blocked_existing_data"
    return "initialize"
