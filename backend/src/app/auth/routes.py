"""
app/auth/routes.py

FastAPI router for email/password authentication, JWT access & refresh token issuance,
HttpOnly cookie management, token refresh, and session validation.
"""

import logging
from typing import Optional
from fastapi import APIRouter, Body, Depends, HTTPException, Request, Response, status
from app.core.config import settings
from app.auth.schemas import (
    GoogleAuthRequest,
    LoginRequest,
    RefreshTokenRequest,
    RegisterRequest,
    RegisterResponse,
    TokenResponse,
    UserResponse,
)
from app.auth.service import AuthService
from app.auth.jwt import (
    create_access_token,
    create_refresh_token,
    decode_refresh_token,
)
from app.auth.dependencies import get_current_user

logger = logging.getLogger(__name__)

auth_router = APIRouter(prefix="/api/auth", tags=["Authentication"])
auth_service = AuthService()


def _issue_token_pair(user: dict, response: Response) -> TokenResponse:
    """Create access + refresh JWTs, set HttpOnly cookies, and build TokenResponse."""
    user_id = str(user["id"])
    token_data = {
        "sub": user_id,
        "user_id": user_id,
        "email": user["email"],
        "name": user["name"],
        "picture": user.get("picture"),
    }
    access_token = create_access_token(data=token_data)
    refresh_token = create_refresh_token(data={"sub": user_id, "user_id": user_id, "email": user["email"], "name": user["name"]})

    is_prod = settings.APP_ENV.lower() == "production"
    samesite_policy = "none" if is_prod else "lax"
    access_max_age = settings.JWT_ACCESS_EXPIRE_MINUTES * 60
    refresh_max_age = settings.JWT_REFRESH_EXPIRE_DAYS * 86400

    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        samesite=samesite_policy,
        secure=is_prod,
        max_age=access_max_age,
        path="/",
    )
    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        samesite=samesite_policy,
        secure=is_prod,
        max_age=refresh_max_age,
        path="/",
    )

    user_model = UserResponse(
        id=user_id,
        name=user["name"],
        email=user["email"],
        picture=user.get("picture"),
        created_at=str(user.get("created_at")) if user.get("created_at") else None,
        last_login_at=str(user.get("last_login_at")) if user.get("last_login_at") else None,
    )

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        expires_in=access_max_age,
        user=user_model,
    )


@auth_router.post(
    "/google",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    summary="Authenticate with Google OAuth ID Token",
    description="Verifies Google ID token credential and issues JWT access & refresh tokens."
)
async def login_with_google(payload: GoogleAuthRequest, response: Response):
    """Authenticate user using Google OAuth ID token and issue JWT access + refresh tokens."""
    user = auth_service.authenticate_google_user(payload.credential)
    logger.info("Authenticated user email=%s via Google OAuth", user["email"])
    return _issue_token_pair(user, response)


@auth_router.post(
    "/register",
    response_model=RegisterResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user account",
    description="Creates a new user with hashed password. User must sign in separately to obtain JWT tokens."
)
async def register(payload: RegisterRequest):
    """Register a new user account without auto-logging in."""
    user = auth_service.register_user(
        name=payload.name,
        email=payload.email,
        password=payload.password,
    )
    logger.info("Registered new user email=%s", user["email"])
    return RegisterResponse(
        message="Account created successfully. Please sign in.",
        user=UserResponse(
            id=str(user["id"]),
            name=user["name"],
            email=user["email"],
            picture=user.get("picture"),
            created_at=str(user.get("created_at")) if user.get("created_at") else None,
            last_login_at=str(user.get("last_login_at")) if user.get("last_login_at") else None,
        ),
    )


@auth_router.post(
    "/login",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    summary="Sign in with email and password",
    description="Verifies credentials and issues JWT access & refresh tokens with HttpOnly cookies."
)
async def login(payload: LoginRequest, response: Response):
    """Authenticate user with email & password and issue access + refresh tokens."""
    user = auth_service.authenticate_user(
        email=payload.email,
        password=payload.password,
    )
    logger.info("Authenticated user email=%s via JWT login", user["email"])
    return _issue_token_pair(user, response)


@auth_router.post(
    "/refresh",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    summary="Refresh expired access token",
    description="Validates refresh_token from HttpOnly cookie or request body and issues a fresh access + refresh token pair."
)
async def refresh_tokens(
    request: Request,
    response: Response,
    payload: Optional[RefreshTokenRequest] = Body(default=None),
):
    """Issue a new access & refresh token pair using a valid refresh token."""
    raw_refresh = request.cookies.get("refresh_token") or (payload.refresh_token if payload else None)
    if not raw_refresh:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token missing. Please sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    decoded = decode_refresh_token(raw_refresh)
    user_id = decoded.get("user_id") or decoded.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token payload.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = auth_service.get_user_by_id(str(user_id))
    if not user:
        user = {
            "id": str(user_id),
            "name": decoded.get("name", "User"),
            "email": decoded.get("email", ""),
            "picture": None,
        }

    return _issue_token_pair(user, response)


@auth_router.get(
    "/me",
    response_model=UserResponse,
    summary="Get Current Logged-in User Profile",
    description="Validates access JWT (via HttpOnly cookie or Bearer header) and returns active user profile."
)
async def get_me(current_user: dict = Depends(get_current_user)):
    """Return the profile data of the currently authenticated user."""
    return UserResponse(
        id=current_user.get("user_id", current_user.get("sub", "")),
        name=current_user.get("name", ""),
        email=current_user.get("email", ""),
        picture=current_user.get("picture"),
    )


@auth_router.post(
    "/logout",
    summary="Logout User",
    description="Clears both HttpOnly access_token and refresh_token cookies."
)
async def logout(response: Response):
    """Log out user by deleting access_token and refresh_token cookies."""
    is_prod = settings.APP_ENV.lower() == "production"
    samesite_policy = "none" if is_prod else "lax"
    response.delete_cookie(
        key="access_token",
        path="/",
        samesite=samesite_policy,
        secure=is_prod,
    )
    response.delete_cookie(
        key="refresh_token",
        path="/",
        samesite=samesite_policy,
        secure=is_prod,
    )
    return {"message": "Logged out successfully"}
