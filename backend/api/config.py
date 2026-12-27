import re
from ipaddress import ip_address
from typing import Literal, Self
from urllib.parse import urlsplit

from pydantic import model_validator
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError
from pydantic_settings import BaseSettings


def _valid_origin(value: str) -> bool:
    try:
        url = urlsplit(value)
        host = url.hostname
        port = url.port
        if not host or port == 0 or len(host) > 253:
            return False
        authority = f"[{host}]" if ":" in host else host
        if port and port != (443 if url.scheme == "https" else 80):
            authority += f":{port}"
        if value != f"{url.scheme}://{authority}":
            return False
        if url.scheme == "http":
            return host in {"localhost", "127.0.0.1", "::1"}
        if url.scheme != "https":
            return False
        if ":" in host or host.split(".")[-1].isdigit():
            return "%" not in host and str(ip_address(host)) == host
        return all(
            re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
            for label in host.split(".")
        )
    except ValueError:
        return False


class Settings(BaseSettings):
    deployment_mode: Literal["legacy", "synthetic"] = "legacy"
    oauth_enabled: str | None = None
    embeddings_enabled: str | None = None
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/centaur"
    github_client_id: str = ""
    github_client_secret: str = ""
    jwt_secret: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expiry_days: int = 30
    gemini_api_key: str = ""
    frontend_url: str = "https://centaur.tools"
    proximity_threshold: float = 0.75
    prior_art_vote_threshold: int = 5

    model_config = {"env_prefix": "CENTAUR_", "hide_input_in_errors": True}

    @property
    def synthetic(self) -> bool:
        return self.deployment_mode == "synthetic"

    @model_validator(mode="after")
    def validate_fixture(self) -> Self:
        if not self.synthetic:
            return self
        if self.oauth_enabled != "false" or self.embeddings_enabled != "false":
            raise ValueError("Synthetic providers must be explicitly disabled")
        if not {"database_url", "jwt_secret", "frontend_url"} <= self.model_fields_set:
            raise ValueError("Missing synthetic settings")
        if len(self.jwt_secret.strip()) < 32 or not _valid_origin(self.frontend_url):
            raise ValueError("Invalid synthetic settings")
        try:
            db = make_url(self.database_url)
            if (
                db.drivername != "postgresql+asyncpg"
                or not db.host or not db.database
                or (db.port is not None and not 1 <= db.port <= 65535)
                or any(c.isspace() for c in self.database_url)
                or "#" in self.database_url
            ):
                raise ValueError
        except (ArgumentError, ValueError):
            raise ValueError("Invalid synthetic database URL") from None
        self.github_client_id = self.github_client_secret = self.gemini_api_key = ""
        return self


settings = Settings()
