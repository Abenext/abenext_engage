# Messaging account verification v0.1.75

Existing AI Chat > Messaging Channels > Verify Connection checks the saved account identity with explicit Administrator HTTPS JSON authorization. It does not change provider settings or register webhooks.

- WhatsApp: saved Phone Number ID, Graph read-only id/verified_name.
- Messenger: saved Page ID, Graph /me id/name with Page access token; returned ID must match.
- Instagram: Facebook Login professional account, Graph account id/username. Instagram Login on graph.instagram.com is not implemented.
- Telegram: bot getMe; token prefix and returned bot ID must match.
- Website: validates local saved agent/source route, no public connectivity claim.

Meta Graph v25.0 pinned deliberately; review supported version before expiry. Fixed provider origins, no proxies/redirects, bounded response and timeout. Never return raw provider response or exception text (Telegram requires bot token in API path). No verified status persisted. No external messaging or customer activation. Real provider tests and installed-site acceptance required.

References:
- https://developers.facebook.com/docs/graph-api/changelog/versions/
- https://developers.facebook.com/docs/graph-api/guides/explorer/
- https://developers.facebook.com/docs/graph-api/reference/page/
- https://developers.facebook.com/docs/instagram-platform/instagram-graph-api/reference/ig-user/
- https://developers.facebook.com/docs/graph-api/reference/whats-app-business-account/phone_numbers/
- https://core.telegram.org/bots/api#getme
