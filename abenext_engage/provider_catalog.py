"""Candidate directory, not a live adapter registry. No credentials or routing."""

CATALOG = [
    {
        "name": "Zong",
        "kind": "Enterprise SIP",
        "url": "https://www.zong.com.pk/business/zong-business-line",
        "steps": [
            "Contact Zong Business for SIP-based business telephony availability and approval for your use case.",
            "Request the assigned SIP endpoint, authentication method, caller ID, channels, codecs and pricing.",
            "Confirm destination eligibility, automated-call consent requirements, and actual billing before connecting.",
            "Save the provider preference here. Do not enter credentials or configure callbacks in Engage until an approved adapter is available."
        ]
    },
    {
        "name": "Jazz Business",
        "kind": "Enterprise SIP",
        "url": "https://jazz.com.pk/business/solutions/connectivity/communication-services",
        "steps": [
            "Request Jazz Business SIP Trunks for your IP-PBX and explain the intended AI calling workflow.",
            "Obtain the provisioned trunk parameters, allowed numbers, channel limits and charges.",
            "Confirm destination eligibility, automated-call consent requirements, and actual billing before connecting.",
            "Save the provider preference here. Do not enter credentials or configure callbacks in Engage until an approved adapter is available."
        ]
    },
    {
        "name": "Gamma",
        "kind": "Enterprise SIP",
        "url": "https://gammagroup.co/partner-solutions/",
        "steps": [
            "Contact Gamma or an authorized partner for SIP trunk provisioning in your market.",
            "Request the approved PBX interoperability guide, trunk authentication, DDI numbers, channel count and tariff.",
            "Confirm destination eligibility, automated-call consent requirements, and actual billing before connecting.",
            "Save the provider preference here. Do not enter credentials or configure callbacks in Engage until an approved adapter is available."
        ]
    },
    {
        "name": "BT Business",
        "kind": "Enterprise SIP",
        "url": "https://business.bt.com/calling-messaging-tools/voip/global-voice-cpaas/",
        "steps": [
            "Contact BT Business about Global Voice / SIP service for your use case.",
            "Obtain the provisioned SIP connection, number allocation, authentication and commercial terms.",
            "Confirm destination eligibility, automated-call consent requirements, and actual billing before connecting.",
            "Save the provider preference here. Do not enter credentials or configure callbacks in Engage until an approved adapter is available."
        ]
    },
    {
        "name": "Twilio",
        "kind": "Programmable voice",
        "url": "https://www.twilio.com/docs/voice/api",
        "steps": [
            "Create or select a Twilio project with Voice access; obtain an approved voice-enabled number.",
            "Identify Account SID and a suitable API credential; review Voice webhooks and bidirectional Media Streams.",
            "Confirm destination eligibility, automated-call consent requirements, and actual billing before connecting.",
            "Save the provider preference here. Do not enter credentials or configure callbacks in Engage until an approved adapter is available."
        ]
    },
    {
        "name": "Telnyx",
        "kind": "Programmable voice",
        "url": "https://telnyx.com/products/voice-api",
        "steps": [
            "Create a Telnyx account and request Voice API access and authorized numbers.",
            "Review the Voice API application, connection identifier, API key, signed webhooks and media streaming documentation.",
            "Confirm destination eligibility, automated-call consent requirements, and actual billing before connecting.",
            "Save the provider preference here. Do not enter credentials or configure callbacks in Engage until an approved adapter is available."
        ]
    },
    {
        "name": "Vonage",
        "kind": "Programmable voice",
        "url": "https://developer.vonage.com/en/voice/voice-api/overview?source=voice",
        "steps": [
            "Create a Voice application and provision an approved number.",
            "Review application ID, private key, answer/event webhook configuration and supported WebSocket audio.",
            "Confirm destination eligibility, automated-call consent requirements, and actual billing before connecting.",
            "Save the provider preference here. Do not enter credentials or configure callbacks in Engage until an approved adapter is available."
        ]
    },
    {
        "name": "Plivo",
        "kind": "Programmable voice",
        "url": "https://www.plivo.com/docs/voice/quickstart/quickstart",
        "steps": [
            "Create a Plivo account, obtain a voice-enabled number and set up a Voice application.",
            "Review Auth ID, Auth Token, answer URL and bidirectional audio streaming guidance.",
            "Confirm destination eligibility, automated-call consent requirements, and actual billing before connecting.",
            "Save the provider preference here. Do not enter credentials or configure callbacks in Engage until an approved adapter is available."
        ]
    },
    {
        "name": "Bandwidth",
        "kind": "Programmable voice",
        "url": "https://dev.bandwidth.com/docs/voice/programmable-voice/",
        "steps": [
            "Obtain Bandwidth Voice API access and approved numbers.",
            "Review account ID, application ID, API credentials, callback endpoints and media streaming requirements.",
            "Confirm destination eligibility, automated-call consent requirements, and actual billing before connecting.",
            "Save the provider preference here. Do not enter credentials or configure callbacks in Engage until an approved adapter is available."
        ]
    },
    {
        "name": "SignalWire",
        "kind": "Programmable voice",
        "url": "https://signalwire.com/docs/platform/voice",
        "steps": [
            "Create a SignalWire Space and obtain a voice-enabled number.",
            "Review project credentials, chosen Voice API interface, callbacks and supported live call audio streaming.",
            "Confirm destination eligibility, automated-call consent requirements, and actual billing before connecting.",
            "Save the provider preference here. Do not enter credentials or configure callbacks in Engage until an approved adapter is available."
        ]
    },
    {
        "name": "Infobip",
        "kind": "Programmable voice / SIP",
        "url": "https://www.infobip.com/docs/voice-and-video",
        "steps": [
            "Request Infobip Voice access and approved voice numbers or SIP service.",
            "Review the account API base URL, scoped API key, Calls API configuration and supported media integration.",
            "Confirm destination eligibility, automated-call consent requirements, and actual billing before connecting.",
            "Save the provider preference here. Do not enter credentials or configure callbacks in Engage until an approved adapter is available."
        ]
    },
    {
        "name": "Custom SIP / PBX",
        "kind": "Bring your own trunk",
        "url": "https://docs.asterisk.org/Configuration/Channel-Drivers/SIP/Configuring-res_pjsip/res_pjsip-Configuration-Examples/",
        "steps": [
            "Use an authorized SIP trunk or existing PBX; confirm permission for automated calls.",
            "Collect provisioned host, port, transport, authentication method, allowed caller IDs, codecs and routing requirements.",
            "Confirm destination eligibility, automated-call consent requirements, and actual billing before connecting.",
            "Save the provider preference here. Do not enter credentials or configure callbacks in Engage until an approved adapter is available."
        ]
    },
    {
        "name": "Other",
        "kind": "Manual provider",
        "url": "",
        "steps": [
            "Enter the actual provider name and obtain its official business voice or SIP documentation.",
            "Confirm the supported calling interface, media access, authentication, numbers and contract terms with the provider.",
            "Confirm destination eligibility, automated-call consent requirements, and actual billing before connecting.",
            "Save the provider preference here. Do not enter credentials or configure callbacks in Engage until an approved adapter is available."
        ]
    }
]

CATALOG[-2:-2] = [
    {
    "name": "Voxtelesys",
    "kind": "Voice API / SIP",
    "url": "https://developer.voxtelesys.com/apis/voice/",
    "steps": [
        "Open a Voxtelesys business account or contact support to enable Voice API or obtain SIP trunk service.",
        "For SIP, obtain assigned host, transport, approved caller IDs and authentication requirements; for Voice API, obtain access credentials and review VoXML and webhook documentation.",
        "Confirm number availability, supported destinations, media integration, permission for automated calling and written charges.",
        "Select Voxtelesys in the agent draft and save. Actual credentials, connection verification and live calls require an approved adapter."
    ]
},
    {
    "name": "Microsoft Teams Phone",
    "kind": "Enterprise phone system",
    "url": "https://learn.microsoft.com/en-us/microsoftteams/direct-routing-migrating",
    "steps": [
        "Ask your Microsoft 365 administrator to confirm Teams Phone licensing and the applicable PSTN connectivity model.",
        "For Direct Routing, work with a supported SBC and authorized carrier; obtain assigned numbers, routing policies and authentication requirements.",
        "Confirm an approved integration path for automated voice, consent and costs. Teams Phone is not a generic voice API.",
        "Save the provider preference only. No Teams credentials or live routing are accepted in this preview."
    ]
}
]

# Directory categories are browsing aids, not verified country coverage.
REGIONAL_NAMES = {"Zong": "PK", "Jazz Business": "PK", "Gamma": "GB", "BT Business": "GB",
                  "Bandwidth": "US", "Voxtelesys": "US"}
for entry in CATALOG:
    entry["region"] = REGIONAL_NAMES.get(entry["name"], "GLOBAL")

PROVIDERS = ("",) + tuple(item["name"] for item in CATALOG)
