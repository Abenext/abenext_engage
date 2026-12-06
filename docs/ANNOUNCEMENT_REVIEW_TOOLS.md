# Announcement generation and language review

Voice Studio supports saved-draft local language identification and one-at-a-time official Azure Speech review generation. It does not detect live caller audio or automatically switch a call, consent, locale or provider. An uncertain or mismatched result requires manual review. Locale preferences do not prove a voice is supported.

## Local detection runtime (operator setup)

Create a separate site-private virtual environment at `sites/<isolated-site>/private/engage-language-venv` with Python 3.11/3.12, install `lingua-language-detector==2.2.0`, and ensure the installed app checkout is available. Model package is large; verify memory/CPU and timeout on the test host. Detector processes only the selected saved review script, does not send it to another service or retain it. Existing agent and route remain unchanged.

## Official Azure review generation

Use an isolated Frappe-only test site and dedicated Speech resource. Follow existing provider-test gate requirements (provider test enabled, E1 disabled). Configure via interactive operator command with region (e.g. eastus) and confirmation CONFIGURE_ISOLATED_ANNOUNCEMENT_SPEECH using announcement_speech_credentials.configure. Resource key entered at hidden prompt, never arguments. No paid request at setup. Set saved speech provider Microsoft Azure, explicit locale e.g. en-US, exact matching neural voice e.g. en-US-JennyNeural (verify availability for your resource). Only saved text for selected role is submitted after explicit per-request charge confirmation. No retries, proxy or redirects. WAV is bounded mono PCM16 8kHz up to 20 seconds, returned for preview/download only. Invalid, stale or failed requests must not be treated as approved. Check charges before retrying uncertainty.

Reference: https://learn.microsoft.com/en-us/azure/ai-services/speech-service/rest-text-to-speech ; https://pypi.org/project/lingua-language-detector/

Other speech providers, actual speech-language detection, multilingual runtime switching, route-bound approval, installation and live UAT remain pending. Do not bypass live authorization. Licensing unchanged.
