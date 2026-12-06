"""Local advisory language identification; no external calls or stored transcript."""
import json
import math
import re
import sys

def choose(values):
    # Scores are model-relative, not calibrated probabilities.
    if not isinstance(values,list) or len(values)<2:return None
    if any(not isinstance(v,(tuple,list)) or len(v)!=2 or not isinstance(v[0],str)
           or not re.fullmatch(r"[a-z]{2}",v[0]) or type(v[1]) not in (int,float)
           or not math.isfinite(v[1]) or not 0<=v[1]<=1 for v in values):return None
    if len({v[0] for v in values})!=len(values):return None
    ranked=sorted(values,key=lambda v:v[1],reverse=True)
    first,second=ranked[:2]
    return first[0] if first[1]>=.80 and first[1]-second[1]>=.25 else None

def detect(text,detector=None):
    if not isinstance(text,str) or not 1<=len(text)<=400:raise ValueError("Bounded review text required")
    if sum(c.isalpha() for c in text)<15:
        return {"language":None,"state":"uncertain"}
    if detector is None:
        from lingua import LanguageDetectorBuilder
        detector=LanguageDetectorBuilder.from_all_languages().build()
    scores=detector.compute_language_confidence_values(text)
    values=[(s.language.iso_code_639_1.name.lower(),s.value) for s in scores]
    language=choose(values)
    return {"language":language,"state":"detected" if language else "uncertain"}

def matching_locale(language,approved_locales):
    # Do not infer regional dialect or silently choose a different language.
    if not isinstance(language,str) or not re.fullmatch(r"[a-z]{2}",language):return None
    matches=[x for x in approved_locales if isinstance(x,str) and x.split("-")[0]==language]
    return matches[0] if len(matches)==1 else None

if __name__=="__main__":
    try:
        result=detect(json.loads(sys.stdin.read(4096)))
        print(json.dumps(result))
    except Exception:
        print(json.dumps({"language":None,"state":"unavailable"}))
