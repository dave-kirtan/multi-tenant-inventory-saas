"""
Authentication Routes

Endpoints:
- POST /auth/register - Create new user account
- POST /auth/login - Get JWT token
- GET /auth/me - Get current user info
- POST /auth/refresh - Refresh JWT token (future)

SECURITY:
- Registration requires valid tenant_id
- Login returns JWT with user info
- Protected endpoints require valid JWT
"""

from fastapi import APIRouter, Depends, HTTPException, status, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import timedelta
from app.core.security import add_to_blocklist
from app.core.limiter import limiter, LIMIT_AUTH_LOGIN, LIMIT_AUTH_REGISTER

from app.core.dependencies import get_db, get_current_user
from app.core import auth
from app.core.config import settings
from app.core.exceptions import AlreadyExistingResource
from app.services.tenant_service import (
    create_tenant,
    get_all_tenants,
    get_tenant,
    update_tenant,
    activate_tenant,
    deactivate_tenant,
    delete_tenant,
)
from app.services.user_service import get_user_by_email, authenticate_user, create_user
from app.models.users import User, UserRole
from app.schemas.users import (
    UserCreate,
    UserLogin,
    UserResponse,
    TokenResponse
)
from app.schemas.tenants import TenantCreate
from app.schemas.signup import TenantSignup

bearer_scheme = HTTPBearer()

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/signup", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit(LIMIT_AUTH_REGISTER)
async def signup(
    request: Request,
    signup_data: TenantSignup,
    session: AsyncSession = Depends(get_db)
):
    """
    Self-service tenant registration — public endpoint.

    Steps:
    1. Check that admin email isn't already taken
    2. Create the tenant (schema + tables)
    3. Create the first admin user
    4. Return a JWT so the user is auto-logged-in

    Returns:
    - JWT token + user info (same shape as /login)
    """
    # 1. Guard against duplicate email
    existing = await get_user_by_email(session, signup_data.admin_email)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Email '{signup_data.admin_email}' is already registered"
        )

    try:
        # 2. Create the tenant (PG schema + tables)
        tenant = await create_tenant(
            session,
            TenantCreate(name=signup_data.company_name)
        )

        # 3. Create admin user for that tenant
        user = await create_user(
            session,
            UserCreate(
                email=signup_data.admin_email,
                password=signup_data.admin_password,
                full_name=signup_data.admin_full_name,
                role=UserRole.ADMIN,
                tenant_id=tenant.id,
            )
        )

        # 4. Issue JWT
        access_token = auth.create_access_token(
            user_id=user.id,
            email=user.email,
            tenant_id=user.tenant_id,
            role=user.role,
            expires_delta=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        )

        return TokenResponse(
            access_token=access_token,
            token_type="bearer",
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            user=UserResponse.model_validate(user),
        )

    except AlreadyExistingResource:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"An organization named '{signup_data.company_name}' already exists"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit(LIMIT_AUTH_REGISTER)
async def register_user(
    request: Request,
    user_data: UserCreate,
    session: AsyncSession = Depends(get_db)
):
    """
    Register a new user
    
    Requirements:
    - Valid email address
    - Strong password (8+ chars, uppercase, lowercase, digit, special char)
    - Valid tenant_id (tenant must exist)
    
    Returns:
    - User object (without password)
    
    Errors:
    - 400: Email already registered
    - 404: Tenant not found
    - 422: Validation error (weak password, invalid email)
    """
    # Verify tenant exists
    tenant = await get_tenant(session, user_data.tenant_id)
    if not tenant:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Tenant with ID {user_data.tenant_id} not found"
        )
    
    # Check if email already exists
    existing_user = await get_user_by_email(session, user_data.email)
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Email '{user_data.email}' is already registered"
        )
    
    try:
        # Create user (password will be hashed in CRUD)
        user = await create_user(session, user_data)
        return user
    
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.post("/login", response_model=TokenResponse)
@limiter.limit(LIMIT_AUTH_LOGIN)
async def login(
    request: Request,
    credentials: UserLogin,
    session: AsyncSession = Depends(get_db)
):
    """Login and get JWT access token"""
    # Authenticate user (checks password, updates last_login)
    user = await authenticate_user(session, credentials)
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"}
        )
    
    # Create JWT token
    access_token = auth.create_access_token(
        user_id=user.id,
        email=user.email,
        tenant_id=user.tenant_id,
        role=user.role,
        expires_delta=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    
    # Build response
    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,  # Convert to seconds
        user=UserResponse.model_validate(user)
    )


@router.get("/me", response_model=UserResponse)
async def get_current_user_info(
    current_user: User = Depends(get_current_user)
):
    """
    Get current authenticated user information
    
    Requires: Valid JWT token in Authorization header
    
    Returns: User object for the authenticated user
    """
    return current_user

@router.post("/logout", status_code=status.HTTP_200_OK)
async def logout(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    current_user: User = Depends(get_current_user),
):
    """Logout — immediately invalidate the current token."""
    token = credentials.credentials
    token_data = auth.decode_access_token(token)

    if token_data and token_data.jti and token_data.exp:
        add_to_blocklist(token_data.jti, token_data.exp)

    return {"message": "Logged out successfully. Token has been revoked."}
