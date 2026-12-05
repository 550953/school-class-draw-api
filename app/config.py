from dataclasses import dataclass
from hashlib import sha256
import hmac
import os
from collections.abc import Mapping


@dataclass(frozen=True)
class AuthConfig:
    key_digests: tuple[bytes, ...]


def load_auth_config(environ: Mapping[str, str] | None = None) -> AuthConfig:
    """Load API key digests from the environment and validate rotation settings."""
    source = os.environ if environ is None else environ
    api_key = source.get("API_KEY")
    if not api_key:
        raise RuntimeError("API_KEY is required")
    if len(api_key) < 32:
        raise RuntimeError("API_KEY must be at least 32 characters")

    current_digest = sha256(api_key.encode("utf-8")).digest()
    previous_key = source.get("API_KEY_PREV") or None
    if previous_key is None:
        return AuthConfig(key_digests=(current_digest,))

    previous_digest = sha256(previous_key.encode("utf-8")).digest()
    if hmac.compare_digest(current_digest, previous_digest):
        raise RuntimeError("API_KEY_PREV must differ from API_KEY")

    return AuthConfig(key_digests=(current_digest, previous_digest))


def get_required_env(name: str) -> str:
    """Return a required environment variable without supplying a secret default."""
    value = os.environ.get(name)
    if value is None or not value.strip():
        raise RuntimeError(f"Required environment variable {name} is not set")
    return value
