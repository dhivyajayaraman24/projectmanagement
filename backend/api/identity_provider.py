"""Environment-driven managed identity provider integration."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlencode

import httpx
import jwt

from api.session_store import AuthAttempt, pkce_challenge

DEFAULT_TIMEOUT_SECONDS = 5.0
CALLBACK_FAILURE_OUTCOMES = frozenset({"cancelled", "expired", "incomplete"})


class IdentityProviderError(Exception):
    """Provider failures that must be shown only as sanitized outcomes."""


def callback_failure_outcome(
    *,
    has_error: bool,
    has_attempt: bool,
    has_code: bool,
) -> str | None:
    """Return the app-controlled outcome for invalid callback boundaries."""
    if has_error:
        return "cancelled"
    if not has_attempt or not has_code:
        return "expired"
    return None


@dataclass(frozen=True)
class ProviderIdentity:
    """Verified provider identity used to create an app session."""

    issuer: str
    subject: str
    display_name: str | None
    token_material: dict[str, str]


@dataclass(frozen=True)
class IdentityProviderSettings:
    """Managed provider configuration read from backend environment."""

    issuer_url: str
    client_id: str
    client_secret: str
    authorize_url: str
    token_url: str
    jwks_url: str
    userinfo_url: str | None
    callback_url: str
    scopes: str
    invited_claim: str
    invited_values: frozenset[str]
    staff_roles: frozenset[str]
    allowed_algorithms: frozenset[str]
    timeout_seconds: float

    @classmethod
    def from_environment(cls) -> IdentityProviderSettings:
        """Load provider settings without exposing them to the browser."""
        issuer_url = os.getenv("OIDC_ISSUER_URL", "").rstrip("/")
        jwks_url = os.getenv("OIDC_JWKS_URL", "")
        if not jwks_url and issuer_url:
            jwks_url = f"{issuer_url}/.well-known/jwks.json"
        return cls(
            issuer_url=issuer_url,
            client_id=os.getenv("OIDC_CLIENT_ID", ""),
            client_secret=os.getenv("OIDC_CLIENT_SECRET", ""),
            authorize_url=os.getenv("OIDC_AUTHORIZE_URL", ""),
            token_url=os.getenv("OIDC_TOKEN_URL", ""),
            jwks_url=jwks_url,
            userinfo_url=os.getenv("OIDC_USERINFO_URL") or None,
            callback_url=os.getenv(
                "OIDC_CALLBACK_URL",
                "http://localhost:8000/auth/callback",
            ),
            scopes=os.getenv("OIDC_SCOPES", "openid profile email"),
            invited_claim=os.getenv("OIDC_INVITED_CLAIM", "app_invited"),
            invited_values=frozenset(
                value.strip().lower()
                for value in os.getenv(
                    "OIDC_INVITED_VALUES",
                    "true,1,yes,accepted,invited,active",
                ).split(",")
                if value.strip()
            ),
            staff_roles=frozenset(
                value.strip().lower()
                for value in os.getenv(
                    "OIDC_STAFF_ROLES",
                    "staff,task_user,employee",
                ).split(",")
                if value.strip()
            ),
            allowed_algorithms=frozenset(
                value.strip()
                for value in os.getenv(
                    "OIDC_ALLOWED_ALGORITHMS",
                    "RS256",
                ).split(",")
                if value.strip()
            ),
            timeout_seconds=float(
                os.getenv("OIDC_TIMEOUT_SECONDS", DEFAULT_TIMEOUT_SECONDS),
            ),
        )

    @property
    def is_configured(self) -> bool:
        """Return whether enough provider settings exist to start login."""
        return all(
            [
                self.issuer_url,
                self.client_id,
                self.client_secret,
                self.authorize_url,
                self.token_url,
                self.jwks_url,
                self.allowed_algorithms,
            ],
        )


class IdentityProvider:
    """Small managed OIDC adapter with bounded network calls."""

    def __init__(self, settings: IdentityProviderSettings | None = None) -> None:
        self.settings = settings or IdentityProviderSettings.from_environment()

    def authorization_url(self, attempt: AuthAttempt) -> str:
        """Build the provider authorization URL for a fresh PKCE flow."""
        if not self.settings.is_configured:
            raise IdentityProviderError("identity provider is not configured")

        query = urlencode(
            {
                "response_type": "code",
                "client_id": self.settings.client_id,
                "redirect_uri": self.settings.callback_url,
                "scope": self.settings.scopes,
                "state": attempt.state,
                "nonce": attempt.nonce,
                "code_challenge": pkce_challenge(attempt.code_verifier),
                "code_challenge_method": "S256",
                "prompt": "login",
            },
        )
        return f"{self.settings.authorize_url}?{query}"

    async def exchange_callback(
        self,
        *,
        code: str,
        attempt: AuthAttempt,
    ) -> ProviderIdentity:
        """Exchange an authorization code and validate returned claims."""
        if not self.settings.is_configured:
            raise IdentityProviderError("identity provider is not configured")

        try:
            async with httpx.AsyncClient(
                timeout=self.settings.timeout_seconds,
                follow_redirects=False,
            ) as client:
                token_response = await client.post(
                    self.settings.token_url,
                    data={
                        "grant_type": "authorization_code",
                        "code": code,
                        "redirect_uri": self.settings.callback_url,
                        "client_id": self.settings.client_id,
                        "client_secret": self.settings.client_secret,
                        "code_verifier": attempt.code_verifier,
                    },
                    headers={"Accept": "application/json"},
                )
                token_response.raise_for_status()
                token_body = token_response.json()
                if not isinstance(token_body, dict):
                    raise IdentityProviderError("invalid token response")
                claims = await self._verified_claims_from_token_body(
                    client,
                    token_body,
                    attempt.nonce,
                )

                access_token = self._string_value(token_body, "access_token")
                if self.settings.userinfo_url and access_token:
                    userinfo_response = await client.get(
                        self.settings.userinfo_url,
                        headers={
                            "Accept": "application/json",
                            "Authorization": f"Bearer {access_token}",
                        },
                    )
                    userinfo_response.raise_for_status()
                    userinfo_body = userinfo_response.json()
                    if not isinstance(userinfo_body, dict):
                        raise IdentityProviderError("invalid userinfo response")
                    claims = self._merge_userinfo_claims(claims, userinfo_body)
        except (httpx.HTTPError, ValueError, TypeError) as exc:
            raise IdentityProviderError("provider verification failed") from exc

        return self._identity_from_claims(claims, token_body, attempt.nonce)

    async def _verified_claims_from_token_body(
        self,
        client: httpx.AsyncClient,
        token_body: dict[str, Any],
        expected_nonce: str,
    ) -> dict[str, Any]:
        """Verify the ID token signature and required OIDC claims."""
        id_token = self._string_value(token_body, "id_token")
        if not id_token:
            raise IdentityProviderError("missing identity token")

        try:
            header = jwt.get_unverified_header(id_token)
            signing_key = await self._signing_key(client, header)
            claims = jwt.decode(
                id_token,
                signing_key,
                algorithms=sorted(self.settings.allowed_algorithms),
                audience=self.settings.client_id,
                issuer=self.settings.issuer_url,
                options={
                    "require": [
                        "iss",
                        "sub",
                        "aud",
                        "exp",
                        "iat",
                        "nonce",
                    ],
                },
            )
        except jwt.PyJWTError as exc:
            raise IdentityProviderError("invalid identity token") from exc

        if not isinstance(claims, dict):
            raise IdentityProviderError("invalid identity token claims")
        if self._string_value(claims, "nonce") != expected_nonce:
            raise IdentityProviderError("missing nonce")
        return claims

    async def _signing_key(
        self,
        client: httpx.AsyncClient,
        header: dict[str, Any],
    ) -> Any:
        """Return the configured JWKS key matching a token header."""
        algorithm = self._string_value(header, "alg")
        if algorithm not in self.settings.allowed_algorithms:
            raise IdentityProviderError("unsupported identity token algorithm")

        key_id = self._string_value(header, "kid")
        jwks_response = await client.get(
            self.settings.jwks_url,
            headers={"Accept": "application/json"},
        )
        jwks_response.raise_for_status()
        jwks_body = jwks_response.json()
        keys = jwks_body.get("keys") if isinstance(jwks_body, dict) else None
        if not isinstance(keys, list):
            raise IdentityProviderError("invalid provider keys")

        for jwk in keys:
            if not isinstance(jwk, dict):
                continue
            if key_id and jwk.get("kid") != key_id:
                continue
            jwk_algorithm = jwk.get("alg")
            if isinstance(jwk_algorithm, str) and jwk_algorithm != algorithm:
                continue
            try:
                return jwt.PyJWK.from_dict(jwk, algorithm=algorithm).key
            except jwt.PyJWTError:
                continue

        raise IdentityProviderError("missing identity token key")

    def _merge_userinfo_claims(
        self,
        verified_claims: dict[str, Any],
        userinfo_claims: dict[str, Any],
    ) -> dict[str, Any]:
        """Merge userinfo without replacing verified identity claims."""
        userinfo_subject = self._string_value(userinfo_claims, "sub")
        if userinfo_subject and userinfo_subject != verified_claims.get("sub"):
            raise IdentityProviderError("invalid userinfo subject")

        protected_claims = {
            "iss",
            "sub",
            "aud",
            "azp",
            "nonce",
            "exp",
            "iat",
            "nbf",
            "auth_time",
        }
        merged = dict(verified_claims)
        for key, value in userinfo_claims.items():
            if key not in protected_claims:
                merged[key] = value
        return merged

    def _identity_from_claims(
        self,
        claims: dict[str, Any],
        token_body: dict[str, Any],
        expected_nonce: str,
    ) -> ProviderIdentity:
        """Validate immutable identity, audience and invitation claims."""
        issuer = self._string_value(claims, "iss")
        subject = self._string_value(claims, "sub")
        if issuer.rstrip("/") != self.settings.issuer_url or not subject:
            raise IdentityProviderError("invalid identity claims")

        audience = claims.get("aud")
        audiences = audience if isinstance(audience, list) else [audience]
        if self.settings.client_id not in audiences:
            raise IdentityProviderError("invalid audience")
        if len(audiences) > 1:
            authorized_party = self._string_value(claims, "azp")
            if authorized_party != self.settings.client_id:
                raise IdentityProviderError("invalid authorized party")

        nonce = self._string_value(claims, "nonce")
        if nonce != expected_nonce:
            raise IdentityProviderError("missing nonce")

        if not self._is_invited(claims):
            raise IdentityProviderError("identity is not invited")

        if self._has_inviter_without_staff_access(claims):
            raise IdentityProviderError("identity is not authorized")

        display_name = (
            self._string_value(claims, "name")
            or self._string_value(claims, "preferred_username")
            or self._string_value(claims, "email")
        )
        token_material = {
            key: value
            for key in ("access_token", "refresh_token", "id_token")
            if (value := self._string_value(token_body, key))
        }
        return ProviderIdentity(
            issuer=issuer.rstrip("/"),
            subject=subject,
            display_name=display_name,
            token_material=token_material,
        )

    def _is_invited(self, claims: dict[str, Any]) -> bool:
        value = claims.get(self.settings.invited_claim)
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            return value.lower() in self.settings.invited_values
        return False

    def _has_inviter_without_staff_access(self, claims: dict[str, Any]) -> bool:
        roles = self._claim_values(claims, "roles") | self._claim_values(
            claims,
            "groups",
        )
        if "inviter" not in roles:
            return False
        return roles.isdisjoint(self.settings.staff_roles)

    def _claim_values(self, claims: dict[str, Any], name: str) -> set[str]:
        value = claims.get(name)
        if isinstance(value, str):
            return {value.lower()}
        if isinstance(value, list):
            return {item.lower() for item in value if isinstance(item, str)}
        return set()

    def _string_value(self, source: dict[str, Any], key: str) -> str:
        value = source.get(key)
        return value if isinstance(value, str) else ""


__all__ = [
    "CALLBACK_FAILURE_OUTCOMES",
    "IdentityProvider",
    "IdentityProviderError",
    "IdentityProviderSettings",
    "ProviderIdentity",
    "callback_failure_outcome",
]
