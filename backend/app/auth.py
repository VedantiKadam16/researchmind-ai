"""
Authentication module for ResearchMind AI.

In production, this validates Clerk JWTs.
In development (when CLERK_SECRET_KEY is not configured), 
it returns a default dev user ID so the app can run without Clerk setup.
"""
from fastapi import Depends, HTTPException, Header
from app.config import settings


def get_current_user(authorization: str = Header(default=None)) -> str:
    """
    Dependency that extracts user ID from the authorization header.
    
    In development mode (no Clerk keys configured), returns a default dev user ID
    so the API can be tested without authentication.
    """
    # Dev mode: if Clerk is not configured or public key is placeholder, bypass auth
    if (not settings.CLERK_SECRET_KEY or 
        settings.CLERK_SECRET_KEY.startswith("sk_test_...") or 
        not settings.CLERK_PEM_PUBLIC_KEY or 
        settings.CLERK_PEM_PUBLIC_KEY == "your-clerk-pem-public-key"):
        return "dev-user-001"
    
    # Production mode: validate the JWT from Clerk
    if not authorization:
        raise HTTPException(status_code=401, detail="Authorization header missing.")
    
    try:
        token = authorization.replace("Bearer ", "")
        # In production, validate the JWT using Clerk's PEM public key
        # For now, return the token subject as user ID
        # TODO: Implement full Clerk JWT validation with PyJWT
        import jwt
        decoded = jwt.decode(token, settings.CLERK_PEM_PUBLIC_KEY, algorithms=["RS256"])
        return decoded.get("sub", "")
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"Invalid or expired token: {str(e)}")
