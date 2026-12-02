const assert=require("node:assert/strict");
const classify=require("../abenext_engage/public/engage_status.js");
for(const [message,expected] of [
 ["Playback stopped. Replay the existing audio without a new AI request.","stopped"],
 ["Playback paused. Use Play or Replay Voice to listen again.","stopped"],
 ["Playing the existing voice sample. No new AI request.","working"],
 ["Playback completed. Replay Voice is available.","success"],
 ["Audio received. Play or replay to check voice quality.","success"],
 ["Running authorized voice test…","working"],
 ["Sending audio and waiting for AI response…","working"],
 ["Saving…","working"],
 ["Save not confirmed. Reload before retrying.","warning"],
 ["Model access verified · audio session and billing not tested","warning"],
 ["Twilio / Google Gemini · Credentials stored · Selected media adapter not accepted · Telephone locked","warning"],
 ["Voice test failed.","error"],
 ["Microphone unavailable or permission denied.","error"],
 ["Conversation context cleared.","stopped"],
 ["Saved configuration loaded.","success"],
 ["Select a saved agent.",""],
 ["",""]
])assert.equal(classify(message),expected,message);
