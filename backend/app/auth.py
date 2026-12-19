"""
Authentication module for ResearchMind AI.

In production, this validates Clerk JWTs using the instance's JWKS.
In development, an absent token can use a default dev user ID when verification
configuration is incomplete. Production never bypasses authentication.
"""
import ipaddress
import logging
from functools import lru_cache
from urllib.parse import urlparse

import jwt
from fastapi import HTTPException, Header, Request
from app.config import settings

logger = logging.getLogger(__name__)


def _valid_jwks_configuration() -> bool:
    try:
        issuer = urlparse(settings.CLERK_JWT_ISSUER)
        api_url = urlparse(settings.CLERK_API_URL)
        issuer_port = issuer.port or 443
        api_port = api_url.port or 443
    except ValueError:
        return False

    return (
        issuer.scheme == "https"
        and api_url.scheme == "https"
        and bool(issuer.hostname)
        and api_url.hostname.lower() == "api.clerk.com"
        and issuer_port > 0
        and api_port > 0
        and api_url.path.rstrip("/") == "/v1"
        and issuer.path in ("", "/")
        and not issuer.username
        and not issuer.password
        and not issuer.query
        and not issuer.fragment
        and not api_url.username
        and not api_url.password
        and not api_url.query
        and not api_url.fragment
    )


@lru_cache(maxsize=4)
def _get_jwks_client(api_url: str, secret_key: str) -> jwt.PyJWKClient:
    return jwt.PyJWKClient(
        f"{api_url.rstrip('/')}/jwks",
        cache_jwk_set=True,
        lifespan=300,
        timeout=5,
        headers={"Authorization": f"Bearer {secret_key}"},
    )


def _is_loopback_request(request: Request) -> bool:
    if request.client is None:
        return False

    try:
        address = ipaddress.ip_address(request.client.host)
    except ValueError:
        return False

    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped:
        address = address.ipv4_mapped
    return address.is_loopback


def get_current_user(
    request: Request,
    authorization: str = Header(default=None),
) -> str:
    """
    Dependency that extracts user ID from the authorization header.
    
    In development mode with incomplete Clerk credentials, requests from
    loopback clients can use the default development user ID.
    """
    secret_configured = bool(settings.CLERK_SECRET_KEY) and not settings.CLERK_SECRET_KEY.startswith(
        "sk_test_..."
    )
    jwt_configured = bool(
        secret_configured
        and settings.CLERK_JWT_ISSUER
        and settings.CLERK_JWT_AUDIENCE
        and settings.CLERK_API_URL
    )

    if settings.FLASK_ENV not in {"development", "production"}:
        raise HTTPException(status_code=503, detail="Application environment is invalid.")

    if settings.FLASK_ENV == "development" and not authorization and not jwt_configured:
        if _is_loopback_request(request):
            return "dev-user-001"
        raise HTTPException(status_code=401, detail="Authorization header missing.")
    
    if not jwt_configured:
        raise HTTPException(status_code=503, detail="Clerk JWT authentication is not fully configured.")

    if not _valid_jwks_configuration():
        raise HTTPException(status_code=503, detail="Clerk JWKS configuration is invalid.")

    if not isinstance(authorization, str) or not authorization:
        raise HTTPException(status_code=401, detail="Authorization header missing.")

    scheme, separator, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not separator or not token or token.strip() != token:
        raise HTTPException(status_code=401, detail="Invalid authentication credentials.")

    try:
        signing_key = _get_jwks_client(
            settings.CLERK_API_URL,
            settings.CLERK_SECRET_KEY,
        ).get_signing_key_from_jwt(token)
        decoded = jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256"],
            issuer=settings.CLERK_JWT_ISSUER,
            audience=settings.CLERK_JWT_AUDIENCE,
            options={"require": ["exp", "iat", "iss", "aud", "sub"]},
        )
        subject = decoded.get("sub")
        if not isinstance(subject, str) or not subject.strip():
            raise jwt.InvalidTokenError("Subject claim is empty or invalid.")
        return subject
    except jwt.PyJWKClientConnectionError as exc:
        logger.warning("Clerk JWKS endpoint unavailable (%s).", type(exc).__name__)
        raise HTTPException(status_code=503, detail="Authentication service temporarily unavailable.") from None
    except jwt.PyJWTError as exc:
        logger.warning("Clerk JWT validation failed (%s).", type(exc).__name__)
        raise HTTPException(status_code=401, detail="Invalid or expired authentication token.") from None
