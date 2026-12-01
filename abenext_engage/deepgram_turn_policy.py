"""Configuration for bounded Deepgram Voice Agent preview; no network calls."""
import re

MODELS=("gpt-4o-mini","gpt-4o","gpt-4.1-mini","gpt-4.1")
def validate_configuration(model,voice,language):
    if model not in MODELS or not isinstance(voice,str) or not re.fullmatch(r"aura-2-[a-z0-9-]{1,60}-en",voice) or language!="English":
        raise ValueError("Unsupported Deepgram preview configuration")

def settings(payload):
    validate_configuration(payload["model"],payload["voice"],payload["language"])
    prompt=("Fictional administrator voice test. Respond briefly in English. No tools or customer data. "
            "Saved greeting context: "+payload["greeting"]+"\nSaved agent instructions: "+payload["instructions"])
    return {"type":"Settings","audio":{"input":{"encoding":"linear16","sample_rate":16000},
            "output":{"encoding":"linear16","sample_rate":24000,"container":"none"}},
            "agent":{"language":"en","listen":{"provider":{"type":"deepgram","model":"nova-3"}},
            "think":{"provider":{"type":"open_ai","model":payload["model"]},"prompt":prompt},
            "speak":{"provider":{"type":"deepgram","model":payload["voice"]}}}}
