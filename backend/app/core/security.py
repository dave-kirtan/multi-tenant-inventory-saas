"""
Token Invalidation Store

THE PROBLEM WITH STATELESS JWTs:
JWT tokens are self-contained and verified by signature alone.
Once issued, the server has no record of them. This creates a gap:

    1. User is deactivated (is_active = False in DB)
    2. Their existing token is still mathematically valid
    3. They can keep making requests until the token expires

In our system tokens expire after 30 minutes (ACCESS_TOKEN_EXPIRE_MINUTES).
That 30-minute window is unacceptable for account deactivation — if an admin
deactivates a compromised account, that account holder can still act for
up to 30 minutes.

THE SOLUTION — Token Blocklist:
When we deactivate a user (or they log out), we add their token's
unique identifier (jti — JWT ID) to a blocklist. The get_current_user
dependency checks this blocklist on every request.
"""

from datetime import datetime, timezone
from typing import Optional
import logging
import redis.asyncio as redis
import os
from dotenv import load_dotenv
load_dotenv()

logger = logging.getLogger(__name__)

REDIS_URL = os.getenv("REDIS_URL")
redis_client = redis.from_url(REDIS_URL, decode_responses=True)

async def add_to_blocklist(jti: str, expires_at: datetime) -> None:
    """
    Adds a JTI to Redis with an automatic expiration.
    """
    # 1. Fix the Timezone Error: Ensure expires_at is UTC-aware
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    
    now = datetime.now(timezone.utc)
    
    # 2. Calculate TTL (Time To Live) in seconds
    # Use max(0, ...) to prevent negative TTLs if the token is already expired
    seconds_remaining = int((expires_at - now).total_seconds())
    ttl = max(0, seconds_remaining)

    if ttl > 0:
        # Store in Redis: Key is "blocklist:{jti}", Value is "1", expires in 'ttl' seconds
        await redis_client.setex(f"blocklist:{jti}", ttl, "1")
        logger.info(f"Token {jti[:8]}... added to Redis blocklist (TTL: {ttl}s)")
    else:
        logger.debug(f"Token {jti[:8]}... already expired, skipping blocklist.")


async def is_blocklisted(jti: str) -> bool:
    """
    Check whether a token has been invalidated.

    Called by get_current_user on every authenticated request.
    Returns True if the token should be rejected.

    Args:
        jti: Token unique ID from the JWT payload

    Returns:
        True if token is on the blocklist (reject request)
        False if token is clean (allow request)
    """
    return await redis_client.exists(f"blocklist:{jti}") > 0


async def remove_from_blocklist(jti: str) -> None:
    """
    Remove a specific token from the blocklist.

    Use case: admin reinstates a user — clear their blocked tokens
    so they can log in again with the same token if it hasn't expired.
    (In practice they'll just log in fresh — this is for completeness.)
    """
    await redis_client.delete(f"blocklist:{jti}")


async def get_blocklist_size() -> int:
    """Return number of entries — useful for monitoring/health checks."""
    return await redis_client.dbsize()