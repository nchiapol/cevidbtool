import io
import tempfile
import unittest
from unittest import mock

from oidchelper.exceptions import OIDCAuthError

from dbtool import create_app
from dbtool.cevidblib.config import ConfigError
from dbtool.cevidblib.filedict import FileFormatError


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

    def upload(self, error):
        self.app.config["TMP_PATH"] = self.tmp.name
        self.manager.login_url.return_value = ("https://idp/a", "sid")
        self.client.get("/login")
        self.manager.get_identity.return_value = {"email": "allowed@example.org"}
        self.client.get("/oidc/verify?code=c&state=s")
        with mock.patch("dbtool.main.Settings"), \
                mock.patch("dbtool.main.Master") as master:
            master.return_value.run.side_effect = error
            return self.client.post(
                "/", data={"file_": (io.BytesIO(b"x"), "list.xlsx")},
                content_type="multipart/form-data", follow_redirects=True)

    def test_known_error_is_shown(self):
        with self.assertLogs(self.app.logger.name, "ERROR") as logs:
            res = self.upload(FileFormatError("Duplicate id 5"))
        self.assertIn("Error: Duplicate id 5", res.get_data(as_text=True))
        self.assertIn("Duplicate id 5", logs.output[0])

    def test_config_error_is_shown(self):
        with self.assertLogs(self.app.logger.name, "ERROR"):
            res = self.upload(ConfigError("x.ini: missing option 'groupid'"))
        self.assertIn("missing option &#39;groupid&#39;", res.get_data(as_text=True))

    def test_unexpected_error_is_hidden_but_logged(self):
        with self.assertLogs(self.app.logger.name, "ERROR") as logs:
            res = self.upload(KeyError("secret-detail"))
        body = res.get_data(as_text=True)
        self.assertIn("Unexpected error", body)
        self.assertNotIn("secret-detail", body)
        self.assertIn("Traceback", logs.output[0])
        self.assertIn("secret-detail", logs.output[0])

    def test_no_cleanup_endpoint(self):
        self.assertEqual(self.client.get("/cleanup").status_code, 404)

    def test_missing_or_placeholder_secret_key_rejected(self):
        base = {
            "TESTING": True,
            "OAUTH": {"provider": "https://idp.example.org",
                      "id": "id", "secret": "secret"},
        }
        for bad in (None, "", "   ", "replace-with-random-value"):
            with self.subTest(secret_key=bad):
                cfg = dict(base)
                if bad is not None:
                    cfg["SECRET_KEY"] = bad
                with self.assertRaises(RuntimeError):
                    create_app(cfg)


if __name__ == "__main__":
    unittest.main()
