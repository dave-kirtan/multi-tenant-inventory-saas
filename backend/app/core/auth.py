"""
Authentication Module - Core Security Functions
"""

from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import uuid4
from passlib.context import CryptContext
import jwt
from jwt.exceptions import InvalidTokenError

from app.core.config import settings
from app.schemas.users import TokenData
from app.models.users import UserRole

# PASSWORD HASHING 
pwd_context = CryptContext(schemes=["sha256_crypt", "bcrypt"], deprecated="auto")

def hash_password(password: str) -> str:
    """Hash a plaintext password using bcrypt"""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Verify a password against its hash
    
    Args:
        plain_password: User's input (e.g., from login form)
        hashed_password: Hash from database
    
    Returns:
        True if password matches, False otherwise
    
    SECURITY: Uses constant-time comparison to prevent timing attacks
    """
    return pwd_context.verify(plain_password, hashed_password)


# JWT TOKEN HANDLING 

def create_access_token(
    user_id: int,
    email: str,
    tenant_id: int,
    role: UserRole,
    expires_delta: Optional[timedelta] = None
) -> str:
    """
    Create a JWT access token
    
    Args:
        user_id: User's database ID
        email: User's email
        tenant_id: Which tenant user belongs to
        role: User's role (for RBAC)
        expires_delta: Custom expiration time (defaults to settings)
    
    Returns:
        Encoded JWT token string
    """
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(
            minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
        )
    
    # Build the payload
    to_encode = {
        "user_id": user_id,
        "email": email,
        "tenant_id": tenant_id,
        "role": role.value,  # Convert enum to string
        "jti": uuid4().hex,
        "exp": expire,
        "iat": datetime.now(timezone.utc)  # Issued at
    }
    
    # Encode and sign
    encoded_jwt = jwt.encode(
        to_encode,
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM
    )
    
    return encoded_jwt


def decode_access_token(token: str) -> Optional[TokenData]:
    """
    Decode and validate a JWT token
    
    Args:
        token: The JWT string
    
    Returns:
        TokenData object if valid, None if invalid/expired
    """
    try:
        # Decode and verify signature
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM]
        )
        
        # Extract claims
        user_id: int = payload.get("user_id")
        email: str = payload.get("email")
        tenant_id: int = payload.get("tenant_id")
        role_str: str = payload.get("role")
        jti: str = payload.get("jti")

        if not all([user_id, email, tenant_id, role_str, jti]):
            return None
        
        # Validate required fields exist
        if user_id is None or email is None or tenant_id is None or role_str is None:
            return None
        
        # Parse role enum
        try:
            role = UserRole(role_str)
        except ValueError:
            return None
        
        # Build TokenData object
        token_data = TokenData(
            user_id=user_id,
            email=email,
            tenant_id=tenant_id,
            role=role,
            jti=jti,
            exp=datetime.fromtimestamp(payload.get("exp"))
        )
        
        return token_data
    
    except InvalidTokenError:
        # Token is invalid, expired, or tampered with
        return None
    except Exception:
        # Any other error (malformed token, etc.)
        return None


def verify_token_expiration(token_data: TokenData) -> bool:
    """
    Check if token has expired
    
    Args:
        token_data: Decoded token data
    
    Returns:
        True if still valid, False if expired
    """
    if token_data.exp is None:
        return False
    
    return datetime.now(timezone.utc) < token_data.exp