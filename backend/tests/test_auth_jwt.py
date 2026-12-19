import json
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock, patch

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException

import app.auth as auth_module
from app.auth import get_current_user


class ClerkJwtValidationTests(unittest.TestCase):
    issuer = "https://issuer.test"
    audience = "researchmind-test"
    api_url = "https://api.clerk.com/v1"
    secret_key = "sk_test_fixture"
    jwks_url = f"{api_url}/jwks"

    @classmethod
    def setUpClass(cls):
        cls.private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        cls.rotated_private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        cls.other_private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        cls.private_key_pem = cls.private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        ).decode()
        cls.rotated_private_key_pem = cls.rotated_private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        ).decode()
        cls.other_private_key_pem = cls.other_private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        ).decode()
        cls.first_jwk = cls.make_jwk(cls.private_key.public_key(), "first-key")
        cls.rotated_jwk = cls.make_jwk(cls.rotated_private_key.public_key(), "rotated-key")

    @staticmethod
    def make_jwk(public_key, kid):
        jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(public_key))
        jwk.update({"kid": kid, "use": "sig", "alg": "RS256"})
        return jwk

    def make_jwks_client(self, *responses):
        client = jwt.PyJWKClient(self.jwks_url, cache_jwk_set=True, lifespan=300, timeout=5)
        client.fetch_data = Mock(side_effect=responses)
        return client

    def jwks(self, *keys):
        return {"keys": list(keys)}

    def claims(self):
        now = datetime.now(timezone.utc)
        return {
            "iss": self.issuer,
            "aud": self.audience,
            "sub": "user_test_123",
            "iat": now,
            "exp": now + timedelta(minutes=5),
        }

    def encode_token(self, claims=None, private_key=None, kid="first-key"):
        return jwt.encode(
            self.claims() if claims is None else claims,
            self.private_key_pem if private_key is None else private_key,
            algorithm="RS256",
            headers={"kid": kid},
        )

    def verify_with_client(self, token, client, environment="production"):
        with patch.object(auth_module, "_get_jwks_client", return_value=client):
            with patch.multiple(
                auth_module.settings,
                FLASK_ENV=environment,
                CLERK_API_URL=self.api_url,
                CLERK_SECRET_KEY=self.secret_key,
                CLERK_JWT_ISSUER=self.issuer,
                CLERK_JWT_AUDIENCE=self.audience,
            ):
                return get_current_user(
                    Mock(client=Mock(host="203.0.113.10")),
                    f"Bearer {token}",
                )

    def test_jwks_client_uses_clerk_backend_api_and_bearer_secret(self):
        auth_module._get_jwks_client.cache_clear()
        try:
            with patch.object(auth_module.jwt, "PyJWKClient") as client_factory:
                auth_module._get_jwks_client(self.api_url, self.secret_key)
        finally:
            auth_module._get_jwks_client.cache_clear()

        client_factory.assert_called_once_with(
            self.jwks_url,
            cache_jwk_set=True,
            lifespan=300,
            timeout=5,
            headers={"Authorization": f"Bearer {self.secret_key}"},
        )

    def assert_rejected_without_details(self, token):
        client = self.make_jwks_client(self.jwks(self.first_jwk))
        with self.assertLogs(auth_module.logger, level="WARNING") as captured:
            with self.assertRaises(HTTPException) as raised:
                self.verify_with_client(token, client)

        self.assertEqual(raised.exception.status_code, 401)
        self.assertEqual(raised.exception.detail, "Invalid or expired authentication token.")
        return captured.output

    def test_valid_jwks_signed_token_returns_subject(self):
        client = self.make_jwks_client(self.jwks(self.first_jwk))
        self.assertEqual(self.verify_with_client(self.encode_token(), client), "user_test_123")
        client.fetch_data.assert_called_once()

    def test_rotated_kid_refreshes_jwks_and_accepts_new_key(self):
        client = self.make_jwks_client(
            self.jwks(self.first_jwk),
            self.jwks(self.first_jwk, self.rotated_jwk),
        )
        token = self.encode_token(
            private_key=self.rotated_private_key_pem,
            kid="rotated-key",
        )

        self.assertEqual(self.verify_with_client(token, client), "user_test_123")
        self.assertEqual(client.fetch_data.call_count, 2)

    def test_unavailable_jwks_fails_closed_without_development_fallback(self):
        token = self.encode_token()
        client = self.make_jwks_client(
            jwt.PyJWKClientConnectionError("private-jwks-diagnostic")
        )

        with self.assertLogs(auth_module.logger, level="WARNING") as captured:
            with self.assertRaises(HTTPException) as raised:
                self.verify_with_client(token, client)

        self.assertEqual(raised.exception.status_code, 503)
        self.assertEqual(
            raised.exception.detail,
            "Authentication service temporarily unavailable.",
        )
        self.assertNotIn("private-jwks-diagnostic", str(captured.output))

    def test_rejects_invalid_issuer(self):
        claims = self.claims()
        claims["iss"] = "https://untrusted-issuer.test"
        self.assert_rejected_without_details(self.encode_token(claims))

    def test_rejects_invalid_audience(self):
        claims = self.claims()
        claims["aud"] = "untrusted-audience"
        self.assert_rejected_without_details(self.encode_token(claims))

    def test_rejects_missing_subject(self):
        claims = self.claims()
        del claims["sub"]
        self.assert_rejected_without_details(self.encode_token(claims))

    def test_rejects_empty_subject(self):
        claims = self.claims()
        claims["sub"] = ""
        self.assert_rejected_without_details(self.encode_token(claims))

    def test_rejects_expired_token(self):
        claims = self.claims()
        claims["exp"] = datetime.now(timezone.utc) - timedelta(seconds=1)
        self.assert_rejected_without_details(self.encode_token(claims))

    def test_rejects_missing_required_issued_at_claim(self):
        claims = self.claims()
        del claims["iat"]
        self.assert_rejected_without_details(self.encode_token(claims))

    def test_rejects_incorrect_signature(self):
        token = self.encode_token(private_key=self.other_private_key_pem)
        self.assert_rejected_without_details(token)

    def test_development_does_not_bypass_invalid_token(self):
        token = self.encode_token(private_key=self.other_private_key_pem)
        client = self.make_jwks_client(self.jwks(self.first_jwk))
        with self.assertLogs(auth_module.logger, level="WARNING"):
            with self.assertRaises(HTTPException) as raised:
                self.verify_with_client(token, client, environment="development")

        self.assertEqual(raised.exception.status_code, 401)

    def test_malformed_token_details_are_not_returned_or_logged(self):
        marker = "sensitive-malformed-token-marker"
        logged = self.assert_rejected_without_details(marker)
        self.assertNotIn(marker, str(logged))
        self.assertNotIn(marker, "Invalid or expired authentication token.")


if __name__ == "__main__":
    unittest.main()
