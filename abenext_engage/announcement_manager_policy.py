"""International announcement authoring preferences; never live admission."""
import re
from abenext_engage.transfer_audio_bundle import ENGLISH
from abenext_engage.transfer_review_flow import ANNOUNCEMENTS

ROLES=("human_requested","unrecognized","no_answer","complex_query")
PROVIDERS=("Manual WAV","Google Cloud","OpenAI","Microsoft Azure","ElevenLabs","Amazon Polly","Other")
GENDERS=("Default","Male","Female")
FIELDS={"country","locale","provider","voice","gender","scripts"}

def defaults():
    return {"country":"","locale":"en","provider":"Manual WAV","voice":"","gender":"Default",
            "scripts":dict(ENGLISH)}

def template(locale):
    if locale=="en" or locale.startswith("en-"):return dict(ENGLISH)
    if locale=="ur" or locale.startswith("ur-"):return dict(ANNOUNCEMENTS)
    return dict.fromkeys(ROLES,"")

def validate(item):
    if not isinstance(item,dict) or set(item)!=FIELDS:raise ValueError("Exact draft fields required")
    country,locale=item["country"],item["locale"]
    if not isinstance(country,str) or not re.fullmatch(r"(?:[A-Z]{2})?",country):
        raise ValueError("Two-letter country preference required")
    # Conservative BCP 47 subset: language, optional script, optional region.
    if not isinstance(locale,str) or not re.fullmatch(r"[a-z]{2,3}(?:-[A-Z][a-z]{3})?(?:-(?:[A-Z]{2}|[0-9]{3}))?",locale):
        raise ValueError("Language tag required, e.g. en-US, ar-SA, zh-Hant-TW")
    if item["provider"] not in PROVIDERS or item["gender"] not in GENDERS:
        raise ValueError("Supported preference required")
    voice=item["voice"]
    if not isinstance(voice,str) or len(voice)>120 or any(ord(c)<32 or c in "<>" for c in voice):
        raise ValueError("Plain voice label required")
    scripts=item["scripts"]
    if not isinstance(scripts,dict) or set(scripts)!=set(ROLES):
        raise ValueError("All four announcement scripts required")
    clean={}
    for role in ROLES:
        value=scripts[role]
        if not isinstance(value,str) or not 1<=len(value.strip())<=400 or any(ord(c)<32 or c in "<>" for c in value):
            raise ValueError("Plain nonempty announcement required: "+role)
        clean[role]=value.strip()
    return {"country":country,"locale":locale,"provider":item["provider"],"voice":voice.strip(),
            "gender":item["gender"],"scripts":clean}
