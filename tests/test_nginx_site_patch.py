import unittest
from release.nginx_site_patch import patch

SITE = "erp.example.com"
PORT = 22968
OTHER = "server { listen 443 ssl; server_name other.example.com; location / { proxy_pass http://other; } }\n"
TARGET = "server {\n listen 443 ssl;\n server_name\n erp.example.com\n ;\n location / { try_files $uri @webserver; }\n}\n"
REDIRECT = "server { listen 80; server_name erp.example.com; return 301 https://$host$request_uri; }\n"


class NginxPatchTest(unittest.TestCase):
    def test_only_target(self):
        original = OTHER + TARGET + REDIRECT
        result = patch(original, SITE, PORT)
        self.assertTrue(result.startswith(OTHER))
        self.assertTrue(result.endswith(REDIRECT))
        self.assertEqual(result.count("proxy_pass http://127.0.0.1:22968;"), 6)
        self.assertIn("proxy_set_header Upgrade $http_upgrade;", result)
        self.assertEqual(patch(result, SITE, PORT), result)

    def test_refusals(self):
        for source in (OTHER, TARGET + TARGET,
                       TARGET.replace(SITE, SITE + " alias.example.com"),
                       TARGET.replace("location /", "location /engage-live"),
                       TARGET.replace("location /", "include unknown.conf; location /"),
                       TARGET[:-2]):
            with self.subTest(source=source):
                with self.assertRaises(ValueError):
                    patch(source, SITE, PORT)

    def test_certbot_options_are_known(self):
        source = TARGET.replace("location /", "include /etc/letsencrypt/options-ssl-nginx.conf; location /")
        self.assertEqual(patch(source, SITE, PORT).count("proxy_pass http://127.0.0.1:22968;"), 6)

    def test_changed_managed_port(self):
        with self.assertRaises(ValueError):
            patch(patch(TARGET, SITE, PORT), SITE, PORT + 1)

    def test_excluded_owner_site(self):
        with self.assertRaises(ValueError):
            patch(TARGET.replace(SITE, "abenext.com"), "abenext.com", PORT)


if __name__ == "__main__":
    unittest.main()
