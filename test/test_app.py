import os
import tempfile
import unittest
from unittest import mock

from oidchelper.exceptions import OIDCAuthError

from dbtool import create_app


class AppTest(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        patcher = mock.patch("oidchelper.flask.OIDCManager")
        self.manager = patcher.start().return_value
        self.addCleanup(patcher.stop)
        self.app = create_app({
            "SECRET_KEY": "test",
            "TESTING": True,
            "WTF_CSRF_ENABLED": False,
            "OAUTH": {"provider": "https://idp.example.org",
                      "id": "id", "secret": "secret"},
        })
        self.app.instance_path = self.tmp.name
        self.app.config["USER"] = {"allowed@example.org": "x.ini"}
        self.client = self.app.test_client()

    def tearDown(self):
        self.tmp.cleanup()

    def test_index_requires_login(self):
        res = self.client.get("/")
        self.assertEqual(res.status_code, 302)
        self.assertIn("/login", res.location)

    def test_login_redirects_to_provider(self):
        self.manager.login_url.return_value = ("https://idp.example.org/a", "sid")
        res = self.client.get("/login")
        self.assertEqual(res.location, "https://idp.example.org/a")

    def test_callback_allowed_user(self):
        self.manager.login_url.return_value = ("https://idp/a", "sid")
        self.client.get("/login")
        self.manager.get_identity.return_value = {"email": "Allowed@Example.org"}
        res = self.client.get("/oidc/verify?code=c&state=s")
        self.assertEqual(res.status_code, 302)
        self.assertEqual(self.client.get("/").status_code, 200)

    def test_callback_unknown_user(self):
        self.manager.login_url.return_value = ("https://idp/a", "sid")
        self.client.get("/login")
        self.manager.get_identity.return_value = {"email": "other@example.org"}
        res = self.client.get("/oidc/verify?code=c&state=s")
        self.assertEqual(res.status_code, 403)

    def test_callback_failure(self):
        self.manager.login_url.return_value = ("https://idp/a", "sid")
        self.client.get("/login")
        self.manager.get_identity.side_effect = OIDCAuthError("bad")
        res = self.client.get("/oidc/verify?code=c&state=s")
        self.assertEqual(res.status_code, 403)

    def test_no_cleanup_endpoint(self):
        self.assertEqual(self.client.get("/cleanup").status_code, 404)


if __name__ == "__main__":
    unittest.main()
