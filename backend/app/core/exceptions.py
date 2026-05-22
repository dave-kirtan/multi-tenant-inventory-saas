from fastapi import HTTPException, status
from typing import Any

class SaaSException(HTTPException):
    """Base exception for the entire application"""
    def __init__(self, status_code: int, detail: str):
        super().__init__(status_code=status_code, detail=detail)

class AlreadyExistingResource(SaaSException):
    def __init__(self, resource: str, identifier: Any):
        super().__init__(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"{resource} '{identifier}' already exists!."
        )

class ResourceNotFoundException(SaaSException):
    def __init__(self, resource: str, identifier: Any):
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"{resource} '{identifier}' not found."
        )

class TenantAccessDeniedException(SaaSException):
    """Fulfills the requirement: Unauthorized tenant access must return 403"""
    def __init__(self):
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access to this tenant's data is prohibited."
        )

class AuthenticationFailedException(SaaSException):
    def __init__(self, detail: str = "Could not validate credentials"):
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=detail
        )