from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode

import httpx
from pydantic import BaseModel, SecretStr

from running_rights_of_way.domain import OAuthToken

AUTHORISE_URL = "https://auth.polar.com/oauth/authorize"
TOKEN_URL = "https://auth.polar.com/oauth/token"
REDIRECT_URI = "http://localhost"
SCOPE = "training_sessions:read sports:read"


class PolarTokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    expires_in: int

    def to_token(self, issued_at: datetime) -> OAuthToken:
        return OAuthToken(
            access_token=self.access_token,
            refresh_token=self.refresh_token,
            expires_at=issued_at + timedelta(seconds=self.expires_in),
        )


class PolarAuthenticator:
    def __init__(self, client_id: str, client_secret: SecretStr, http: httpx.Client):
        self.client_id = client_id
        self.client_secret = client_secret
        self.http = http

    def authorise_url(self) -> str:
        query = {"client_id": self.client_id, "response_type": "code", "scope": SCOPE, "redirect_uri": REDIRECT_URI}
        return f"{AUTHORISE_URL}?{urlencode(query)}"

    def exchange_code(self, code: str) -> OAuthToken:
        return self._request_token({"grant_type": "authorization_code", "code": code, "redirect_uri": REDIRECT_URI})

    def refresh(self, token: OAuthToken) -> OAuthToken:
        return self._request_token({"grant_type": "refresh_token", "refresh_token": token.refresh_token})

    def _request_token(self, grant: dict[str, str]) -> OAuthToken:
        issued_at = datetime.now(UTC)
        response = self.http.post(
            TOKEN_URL,
            data=grant,
            auth=(self.client_id, self.client_secret.get_secret_value()),
            headers={"Accept": "application/json"},
        )
        response.raise_for_status()
        return PolarTokenResponse.model_validate(response.json()).to_token(issued_at)
