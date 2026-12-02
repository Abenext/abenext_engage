"""Consolidated test inventory. No external calls or claims of live acceptance."""
MILESTONES=(
(1,"Universal SIP/PBX Engine","engage_providers","Saved route; local SIP/RTP; approved isolated TLS probe","Remote SIP registration, authentication, SRTP and interoperability"),
(2,"Incoming Calls","engage_history","Isolated signed Twilio proof","Authorized live inbound carrier and agent routing"),
(3,"Outgoing Calls","engage_studio","Isolated E1 call proof","Authorized outbound carrier, limits and lifecycle"),
(4,"Continuous AI Voice","engage_studio","Microphone turns and isolated speech lab","Full-duplex production streaming and interruption"),
(5,"Messaging Webhooks","engage_chat","Signed callback rehearsal and local HTTP smoke","Public ingress, subscriptions, real payload retention"),
(6,"Automatic AI Replies","engage_chat","Selected-agent fictional preview and local reply","Live AI inbox/outbox, consent and dispatch"),
(7,"Website Live Chat","engage_chat","Local browser widget","Public embeddable widget, abuse and tenant controls"),
(8,"Automatic Call Management","engage_execution","Simulation, review draft and follow-up","Actual scheduled dialing, review automation and retries"),
(9,"AI Provider Acceptance","engage_ai_settings","Eight provider configurations; explicit per-provider test","Actual provider model/voice and multilingual acceptance"),
(10,"Usage, Cost & Reports","engage_billing","Test usage and scenario cost","Provider reconciliation and actual billing"),
(11,"Customer Onboarding","engage_onboarding","Setup and upgrade preflight; isolated ZIP","Self-service, entitlement and automatic rollback"),
(12,"Final Product Acceptance","engage_onboarding","Structural and local smoke","Separate v15/v16, HTTP permissions, browser, tenant and provider acceptance"),
)

def milestones():
    return [{"number":n,"title":title,"route":route,"test":test,"remaining":remaining,"accepted":False} for n,title,route,test,remaining in MILESTONES]
