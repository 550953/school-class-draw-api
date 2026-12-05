from hashlib import sha256
import hmac

from fastapi import Header, HTTPException, Request


def require_api_key(
    request: Request,
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
) -> None:
    """Authenticate every protected route with constant-time digest comparisons."""
    presented_digest = sha256((x_api_key or "").encode("utf-8")).digest()
    matched = False
    for expected_digest in request.app.state.auth_config.key_digests:
        # Bitwise OR ensures every configured key is compared, even after a match.
        matched = hmac.compare_digest(presented_digest, expected_digest) | matched

    if not matched:
        raise HTTPException(status_code=401, detail="unauthorized")
