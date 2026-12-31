"""The Urdu consent messages for a carrier that has no Urdu voice.

Twilio offers no Urdu voice, but its Hindi voices pronounce Urdu words correctly
when they are written in Devanagari. The wording says the same as the Urdu text in
live_call_flow; change both together.
"""
VOICE="Google.hi-IN-Wavenet-A"
LOCALE="hi-IN"
AGREE="रज़ामंदी के लिए एक दबाएँ, इनकार के लिए कॉल बंद करें।"


def reads_devanagari(voice):
    return isinstance(voice,str) and ("hi-IN" in voice or voice in ("Polly.Aditi","Polly.Kajal-Neural"))


def assistant(public_search=False):
    if public_search:
        return ("यह अवामी मालूमात के लिए ख़ुदकार ए आई मुआविन है। आप की आवाज़ ए आई फ़राहम करने वाली कंपनी प्रोसेस करेगी, "
                "और अवामी सवालात गूगल सर्च को भेजे जा सकते हैं। ज़ाती या ख़ुफ़िया मालूमात न बताएँ। "+AGREE)
    return "यह एक ख़ुदकार ए आई मुआविन है। आप की आवाज़ ए आई फ़राहम करने वाली कंपनी के ज़रिये प्रोसेस होगी। "+AGREE


def records(options,commitment_drafts=False):
    items=[text for key,text in (("recording","आवाज़ की रिकॉर्डिंग"),("transcript","गुफ़्तगू की तहरीर महफ़ूज़ करना"),
                                 ("automatic_summary","आप की गुफ़्तगू का ए आई ख़ुलासा बनाना")) if options[key]]
    text="इस कॉल में "+", ".join(items)+" शामिल है। रिकॉर्ड ज़्यादा से ज़्यादा "+str(options["retention_days"])+" दिन महफ़ूज़ रहेगा। "
    if commitment_drafts:
        text+=("ए आई तय शुदा अगली कॉल की तफ़सीलात तजवीज़ कर सकता है। अमले की मंज़ूरी के बाद अंदरूनी काम बन सकता है, और मंज़ूर शुदा "
               "तफ़सीलात गुफ़्तगू की तहरीर की मुद्दत ख़त्म होने के बाद भी कारोबारी रिकॉर्ड में रह सकती हैं। ")
    return text+AGREE
