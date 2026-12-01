"""Account configuration only; this policy grants no telephony execution."""
import re
from abenext_engage.provider_test_policy import validate_credentials

CONFIRM="AUTHORIZE_TWILIO_ACCOUNT_CONFIGURATION"

def permitted(apps,user,flag):
    return "abenext_engage" in apps and user=="Administrator" and type(flag) is int and flag==1

def validate(sid,token,number):
    sid,token=validate_credentials(sid,token)
    if not isinstance(number,str) or not re.fullmatch(r"\+[1-9][0-9]{7,14}",number):
        raise ValueError("Enter an authorized calling number in E.164 format")
    return {"sid":sid,"token":token,"calling_number":number}

def masked(value):
    return "••••"+value[-4:] if isinstance(value,str) and len(value)>=4 else ""
