"""The Urdu consent messages for a carrier that has no Urdu voice.

Twilio offers no Urdu voice, but its Hindi voices pronounce Urdu words correctly
when they are written in Devanagari. The wording says the same as the Urdu text in
live_call_flow; change both together.
"""
# Twilio carries Google's Chirp 3 HD voices under the same names as Gemini's,
# so the opening message is spoken by the very voice that then talks.
AGENTS=("Kore","Puck","Aoede","Charon","Zephyr")
MALE_AGENTS=("Puck","Charon")
LOCALE="hi-IN"
AGREE="रज़ामंदी के लिए एक दबाएँ, इनकार के लिए कॉल बंद करें।"


def gender(agent_voice):
    return "male" if agent_voice in MALE_AGENTS else "female"


def voice_for(agent_voice):
    """The opening message in the voice of the agent that follows it."""
    return "Google.hi-IN-Chirp3-HD-"+(agent_voice if agent_voice in AGENTS else "Kore")


def english(agent_voice):
    """Attributes for an English message in the same voice; the carrier's default without one."""
    return {"voice":"Google.en-US-Chirp3-HD-"+agent_voice,"language":"en-US"} if agent_voice in AGENTS else {}


def reads_devanagari(voice):
    return isinstance(voice,str) and ("hi-IN" in voice or voice in ("Polly.Aditi","Polly.Kajal-Neural"))


def assistant(public_search=False,company=""):
    if public_search:
        return ("यह अवामी मालूमात के लिए ख़ुदकार ए आई मुआविन है। आप की आवाज़ ए आई फ़राहम करने वाली कंपनी प्रोसेस करेगी, "
                "और अवामी सवालात गूगल सर्च को भेजे जा सकते हैं। ज़ाती या ख़ुफ़िया मालूमात न बताएँ। "+AGREE)
    who="यह "+company+" का ए आई मुआविन है। " if company else "यह एक ख़ुदकार ए आई मुआविन है। "
    return "अस्सलाम अलैकुम। "+who+"आप की आवाज़ ए आई फ़राहम करने वाली कंपनी के ज़रिये प्रोसेस होगी। "+AGREE


def records(options,commitment_drafts=False):
    items=[text for key,text in (("recording","आवाज़ की रिकॉर्डिंग"),("transcript","गुफ़्तगू की तहरीर महफ़ूज़ करना"),
                                 ("automatic_summary","आप की गुफ़्तगू का ए आई ख़ुलासा बनाना")) if options[key]]
    text="इस कॉल में "+", ".join(items)+" शामिल है। रिकॉर्ड ज़्यादा से ज़्यादा "+str(options["retention_days"])+" दिन महफ़ूज़ रहेगा। "
    if commitment_drafts:
        text+=("ए आई तय शुदा अगली कॉल की तफ़सीलात तजवीज़ कर सकता है। अमले की मंज़ूरी के बाद अंदरूनी काम बन सकता है, और मंज़ूर शुदा "
               "तफ़सीलात गुफ़्तगू की तहरीर की मुद्दत ख़त्म होने के बाद भी कारोबारी रिकॉर्ड में रह सकती हैं। ")
    return text+AGREE
