"""Opt-in bilingual language observation, not consent or carrier route selection."""
from abenext_engage.language_detection import detect

def enabled(route):
    return (route.get("bilingual_language_review") is True
            and route.get("language")=="English + Urdu"
            and route.get("settings",{}).get("transcript") is True)

def instruction(route):
    if not enabled(route):raise ValueError("Exact approved bilingual transcript route required")
    return ("Within the approved English and Urdu languages, automatically adapt your spoken replies "
            "to the caller's clear current language. If mixed or uncertain, ask which of these two "
            "languages they prefer. Never infer a country, change the approved call route, "
            "or treat language selection as consent. Do not switch to another language.")

class Monitor:
    def __init__(self,detector=None):
        self.detector=detector
        self.previous=None
        self.confirmed=None
        self.observations=0
    def observe(self,text):
        if not isinstance(text,str) or not 1<=len(text)<=400:
            self.previous=None
            return
        self.observations+=1
        if self.detector is None:
            from lingua import LanguageDetectorBuilder
            self.detector=LanguageDetectorBuilder.from_all_languages().with_low_accuracy_mode().build()
        language=detect(text,self.detector)["language"]
        if language not in ("en","ur"):
            self.previous=None
            return
        if language==self.previous:self.confirmed=language
        self.previous=language

def turn_text(bridge,event):
    if bridge.language_monitor is None or not isinstance(event,dict):return None
    content=event.get("serverContent",{})
    if not isinstance(content,dict) or content.get("interrupted") or not content.get("turnComplete"):return None
    incoming=content.get("inputTranscription",{})
    fragment=incoming.get("text","") if isinstance(incoming,dict) else ""
    if not isinstance(fragment,str):return None
    text=bridge.fragments["tester"]+fragment
    return text if 1<=len(text)<=400 else None
