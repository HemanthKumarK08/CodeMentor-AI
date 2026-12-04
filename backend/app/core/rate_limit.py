import os
import sys
from fastapi import Request
from slowapi import Limiter

from app.core.config import settings


def get_secure_client_ip(request: Request) -> str:
    """
    Extracts client IP address securely:
    - If the direct socket peer is a configured trusted proxy (e.g. 127.0.0.1 for local Nginx reverse proxy),
      parse the X-Forwarded-For header and extract the original client IP.
    - If the direct socket peer is NOT in TRUSTED_PROXIES, ignore untrusted X-Forwarded-For headers
      to prevent IP spoofing attacks and rate-limiting evasion.
    """
    client = request.client
    if not client:
        return "127.0.0.1"

    peer_ip = client.host
    if peer_ip in settings.TRUSTED_PROXIES:
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            # Format: <client>, <proxy1>, <proxy2>
            client_ip = forwarded.split(",")[0].strip()
            if client_ip:
                return client_ip
        real_ip = request.headers.get("X-Real-IP")
        if real_ip:
            return real_ip.strip()

    return peer_ip


def is_rate_limiting_enabled() -> bool:
    """Disable rate limiting during automated test runs unless explicitly tested."""
    if "pytest" in sys.modules or os.environ.get("PYTEST_CURRENT_TEST") or settings.ENVIRONMENT == "test":
        return os.environ.get("ENABLE_TEST_RATE_LIMIT") == "1"
    return True


limiter = Limiter(
    key_func=get_secure_client_ip,
    default_limits=["120/minute"],
    enabled=is_rate_limiting_enabled(),
    storage_uri=settings.RATELIMIT_STORAGE_URI,
    in_memory_fallback_enabled=True,
    swallow_errors=True,
)
