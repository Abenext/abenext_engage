"""Deletion guard for provider credentials, including disabled setup modes."""
import os
from pathlib import Path
from abenext_engage.agent_policy import valid_id


def credentials_present(private, name):
    if not valid_id(name):
        raise ValueError("Invalid provider ID")
    for prefix in ("engage-provider-", "engage-twilio-account-", "engage-common-account-"):
        path = Path(private) / (prefix + name + ".enc")
        try:
            os.lstat(path)
        except FileNotFoundError:
            continue
        return True
    return False
