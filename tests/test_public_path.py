"""The site finds out by itself that Twilio cannot reach the voice service."""
import json
import unittest
from abenext_engage.public_path import problem

HEALTH = json.dumps({"service": "abenext-engage-media"}).encode()


def server(health=(200, HEALTH), consent=(403, b"Unavailable"), media=(403, b"")):
    answers = {"/engage-live/health": health, "/engage-live/consent": consent, "/engage-live/media": media}
    return lambda site, method, path, headers=None, body=None: answers[path]


class PublicPath(unittest.TestCase):
    def test_working(self):
        self.assertIsNone(problem("a.example.com", server()))

    def test_page_answered_by_the_site_itself(self):
        self.assertEqual(problem("a.example.com", server(health=(404, b"<html>"))), "path")
        self.assertEqual(problem("a.example.com", server(health=(200, b"[]"))), "path")
        self.assertEqual(problem("a.example.com", server(consent=(400, b"CSRF"))), "path")

    def test_websocket_key_is_valid(self):
        import base64
        seen = {}

        def ask(site, method, path, headers=None, body=None):
            seen.update(headers or {})
            return server()(site, method, path)
        problem("a.example.com", ask)
        self.assertEqual(len(base64.b64decode(seen["Sec-WebSocket-Key"], validate=True)), 16)

    def test_no_websocket(self):
        self.assertEqual(problem("a.example.com", server(media=(404, b""))), "websocket")

    def test_own_address_unreachable_is_not_a_verdict(self):
        def fail(*a, **k):
            raise OSError
        self.assertIsNone(problem("a.example.com", fail))


if __name__ == "__main__":
    unittest.main()
