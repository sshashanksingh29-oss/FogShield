"""Authentication helper supporting Cognito JWT claims and local dev mode."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from src.common.config import get_settings


@dataclass(frozen=True)
class AuthUser:
    """Authenticated caller identity."""

    user_id: str
    email: str


def extract_user(event: dict[str, Any], required: bool = True) -> AuthUser | None:
    """Extract caller identity from Cognito claims or local dev headers."""
    claims = (
        event.get("requestContext", {})
        .get("authorizer", {})
        .get("claims", {})
    )
    if claims and claims.get("sub"):
        return AuthUser(
            user_id=str(claims["sub"]),
            email=str(claims.get("email", "traveller@fogshield.local")),
        )

    settings = get_settings()
    if settings.is_local:
        headers = {k.lower(): v for k, v in (event.get("headers") or {}).items()}
        demo_id = headers.get("x-demo-user-id")
        demo_email = headers.get("x-demo-user-email", "demo.traveller@fogshield.local")
        if demo_id:
            return AuthUser(user_id=demo_id, email=demo_email)
        auth_header = headers.get("authorization", "")
        if auth_header.lower().startswith("bearer demo-"):
            token_user = auth_header.split(" ", 1)[1].strip()
            return AuthUser(user_id=token_user, email=demo_email)
        if not required:
            return None
        return AuthUser(user_id="demo-user-1", email=demo_email)

    if required:
        raise PermissionError("Authentication required.")
    return None
