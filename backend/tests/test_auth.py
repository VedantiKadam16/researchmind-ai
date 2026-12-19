import importlib
import os
import unittest
from unittest.mock import Mock, patch

from fastapi import HTTPException

import app.auth as auth_module
import app.config as config_module
from app.auth import get_current_user


def request_from(host):
    return Mock(client=Mock(host=host))


class AuthenticationConfigurationTests(unittest.TestCase):
    def test_missing_flask_env_defaults_to_production_and_fails_closed(self):
        with patch.dict(os.environ):
            os.environ.pop("FLASK_ENV", None)
            with patch("dotenv.load_dotenv"):
                config = importlib.reload(config_module)

            self.assertEqual(config.settings.FLASK_ENV, "production")
            with patch.object(auth_module, "settings", config.settings):
                with patch.multiple(
                    config.settings,
                    CLERK_JWT_ISSUER="",
                    CLERK_JWT_AUDIENCE="",
                    CLERK_SECRET_KEY="",
                ):
                    with self.assertRaises(HTTPException) as raised:
                        get_current_user(request_from("203.0.113.10"))

            self.assertEqual(raised.exception.status_code, 503)

    def test_development_without_clerk_credentials_uses_dev_user(self):
        with patch.multiple(
            auth_module.settings,
            FLASK_ENV="development",
            CLERK_JWT_ISSUER="",
            CLERK_JWT_AUDIENCE="",
            CLERK_SECRET_KEY="",
        ):
            self.assertEqual(
                get_current_user(request_from("127.0.0.1"), None),
                "dev-user-001",
            )

    def test_development_with_incomplete_clerk_credentials_uses_dev_user(self):
        with patch.multiple(
            auth_module.settings,
            FLASK_ENV="development",
            CLERK_JWT_ISSUER="https://issuer.test",
            CLERK_JWT_AUDIENCE="",
            CLERK_SECRET_KEY="",
        ):
            self.assertEqual(
                get_current_user(request_from("::1"), None),
                "dev-user-001",
            )

    def test_development_without_clerk_credentials_rejects_network_clients(self):
        with patch.multiple(
            auth_module.settings,
            FLASK_ENV="development",
            CLERK_JWT_ISSUER="",
            CLERK_JWT_AUDIENCE="",
            CLERK_SECRET_KEY="",
        ):
            with self.assertRaises(HTTPException) as raised:
                get_current_user(request_from("203.0.113.10"), None)

        self.assertEqual(raised.exception.status_code, 401)
        self.assertEqual(raised.exception.detail, "Authorization header missing.")

    def test_development_without_clerk_credentials_rejects_missing_client(self):
        with patch.multiple(
            auth_module.settings,
            FLASK_ENV="development",
            CLERK_JWT_ISSUER="",
            CLERK_JWT_AUDIENCE="",
            CLERK_SECRET_KEY="",
        ):
            with self.assertRaises(HTTPException) as raised:
                get_current_user(Mock(client=None), None)

        self.assertEqual(raised.exception.status_code, 401)

    def test_production_without_clerk_credentials_fails_closed(self):
        with patch.multiple(
            auth_module.settings,
            FLASK_ENV="production",
            CLERK_JWT_ISSUER="",
            CLERK_JWT_AUDIENCE="",
            CLERK_SECRET_KEY="",
        ):
            with self.assertRaises(HTTPException) as raised:
                get_current_user(request_from("203.0.113.10"))

        self.assertEqual(raised.exception.status_code, 503)

    def test_production_with_incomplete_clerk_credentials_fails_closed(self):
        with patch.multiple(
            auth_module.settings,
            FLASK_ENV="production",
            CLERK_JWT_ISSUER="https://issuer.test",
            CLERK_JWT_AUDIENCE="researchmind-test",
            CLERK_SECRET_KEY="",
        ):
            with self.assertRaises(HTTPException) as raised:
                get_current_user(request_from("203.0.113.10"))

        self.assertEqual(raised.exception.status_code, 503)

    def test_production_without_expected_jwt_claims_fails_closed(self):
        with patch.multiple(
            auth_module.settings,
            FLASK_ENV="production",
            CLERK_JWT_ISSUER="",
            CLERK_JWT_AUDIENCE="",
            CLERK_SECRET_KEY="",
        ):
            with self.assertRaises(HTTPException) as raised:
                get_current_user(request_from("203.0.113.10"))

        self.assertEqual(raised.exception.status_code, 503)

    def test_production_with_invalid_clerk_api_url_fails_closed(self):
        with patch.multiple(
            auth_module.settings,
            FLASK_ENV="production",
            CLERK_API_URL="https://untrusted.test/v1",
            CLERK_JWT_ISSUER="https://issuer.test",
            CLERK_JWT_AUDIENCE="researchmind-test",
            CLERK_SECRET_KEY="sk_test_secret",
        ):
            with self.assertRaises(HTTPException) as raised:
                get_current_user(request_from("203.0.113.10"), None)

        self.assertEqual(raised.exception.status_code, 503)

    def test_production_with_configured_credentials_requires_authorization(self):
        with patch.multiple(
            auth_module.settings,
            FLASK_ENV="production",
            CLERK_API_URL="https://api.clerk.com/v1",
            CLERK_JWT_ISSUER="https://issuer.test",
            CLERK_JWT_AUDIENCE="researchmind-test",
            CLERK_SECRET_KEY="sk_test_secret",
        ):
            with self.assertRaises(HTTPException) as raised:
                get_current_user(request_from("203.0.113.10"), None)

        self.assertEqual(raised.exception.status_code, 401)

    def test_invalid_flask_env_fails_closed(self):
        with patch.multiple(
            auth_module.settings,
            FLASK_ENV="staging",
            CLERK_API_URL="https://api.clerk.com/v1",
            CLERK_JWT_ISSUER="https://issuer.test",
            CLERK_JWT_AUDIENCE="researchmind-test",
            CLERK_SECRET_KEY="sk_test_secret",
        ):
            with self.assertRaises(HTTPException) as raised:
                get_current_user(request_from("203.0.113.10"))

        self.assertEqual(raised.exception.status_code, 503)


if __name__ == "__main__":
    unittest.main()
