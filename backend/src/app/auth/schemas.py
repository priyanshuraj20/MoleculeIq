"""
app/auth/schemas.py

Pydantic schemas for email/password authentication, user profiles, and JWT access/refresh tokens.
"""

from typing import Optional
from pydantic import BaseModel, Field, field_validator


class GoogleAuthRequest(BaseModel):
    """Payload received from frontend containing Google OAuth ID token credential."""
    credential: str = Field(..., description="Google OAuth ID Token Credential string")


class RegisterRequest(BaseModel):
    """Payload for registering a new user account."""
    name: str = Field(..., min_length=2, max_length=100, description="Full name")
    email: str = Field(..., min_length=5, max_length=255, description="Email address")
    password: str = Field(..., min_length=6, max_length=128, description="Password (min 6 characters)")

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("Name must be at least 2 characters.")
        return cleaned

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        cleaned = v.strip().lower()
        if "@" not in cleaned or "." not in cleaned.split("@")[-1]:
            raise ValueError("Please provide a valid email address.")
        return cleaned


class LoginRequest(BaseModel):
    """Payload for logging in with email and password."""
    email: str = Field(..., min_length=5, max_length=255, description="Email address")
    password: str = Field(..., min_length=1, max_length=128, description="Account password")

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: str) -> str:
        return v.strip().lower()


class RefreshTokenRequest(BaseModel):
    """Optional JSON body payload for refreshing an expired access token."""
    refresh_token: Optional[str] = Field(default=None, description="Refresh JWT token")


class UserResponse(BaseModel):
    """User profile data returned to client."""
    id: str
    name: str
    email: str
    picture: Optional[str] = None
    created_at: Optional[str] = None
    last_login_at: Optional[str] = None


class RegisterResponse(BaseModel):
    """Response returned after successful registration (without issuing auth tokens)."""
    message: str
    user: UserResponse


class TokenResponse(BaseModel):
    """Authentication response payload containing JWT access & refresh tokens and user profile."""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserResponse
