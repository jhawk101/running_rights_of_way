from datetime import UTC, datetime, timedelta
from pathlib import Path

from running_rights_of_way.domain import OAuthToken
from running_rights_of_way.ports import TokenRefresher, TokenStore

EXPIRY_MARGIN = timedelta(minutes=5)


class JsonTokenStore:
    def __init__(self, path: Path):
        self.path = path

    def load(self) -> OAuthToken:
        return OAuthToken.model_validate_json(self.path.read_text())

    def save(self, token: OAuthToken) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.touch(mode=0o600)
        self.path.write_text(token.model_dump_json())


class RefreshingTokenProvider:
    def __init__(self, store: TokenStore, refresher: TokenRefresher):
        self.store = store
        self.refresher = refresher

    def access_token(self) -> str:
        token = self.store.load()
        if token.expires_at - EXPIRY_MARGIN <= datetime.now(UTC):
            token = self.refresher.refresh(token)
            self.store.save(token)
        return token.access_token
