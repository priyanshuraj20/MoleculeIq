"""
app/auth/service.py

Service layer for email/password authentication, PBKDF2 password hashing,
and Supabase PostgreSQL user persistence with in-memory fallback resilience.
"""

import hashlib
import hmac
import logging
import secrets
import uuid
from datetime import datetime, timezone
from typing import Dict, Any, Optional
from fastapi import HTTPException, status
from google.oauth2 import id_token
from google.auth.transport import requests as google_requests
from app.core.config import settings
from app.infrastructure.database.user_repository import UserRepository

logger = logging.getLogger(__name__)

_PBKDF2_ITERATIONS = 200_000


def hash_password(password: str) -> str:
    """Hash a plaintext password using PBKDF2-HMAC-SHA256 with a random 16-byte salt."""
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        _PBKDF2_ITERATIONS,
    ).hex()
    return f"pbkdf2_sha256${_PBKDF2_ITERATIONS}${salt}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Constant-time verification of a plaintext password against a stored PBKDF2 hash."""
    try:
        algorithm, iter_str, salt, expected_digest = stored_hash.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        iterations = int(iter_str)
        actual_digest = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt.encode("utf-8"),
            iterations,
        ).hex()
        return hmac.compare_digest(actual_digest, expected_digest)
    except Exception:
        return False


class AuthService:
    """Handles email/password registration, login, and user persistence."""

    def __init__(self, user_repo: Optional[UserRepository] = None):
        self.user_repo = user_repo or UserRepository()
        # In-memory fallback store used only if Supabase is paused or unreachable
        self._fallback_users: Dict[str, Dict[str, Any]] = {}

    def register_user(self, name: str, email: str, password: str) -> Dict[str, Any]:
        """
        Register a new user with email and password.
        Raises 409 Conflict if the email is already registered.
        """
        normalized_email = email.strip().lower()
        pw_hash = hash_password(password)

        try:
            existing = self.user_repo.get_by_email(normalized_email)
            if existing:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="An account with this email already exists. Please sign in.",
                )

            return self.user_repo.create_user(
                name=name.strip(),
                email=normalized_email,
                password_hash=pw_hash,
            )
        except HTTPException as http_err:
            if http_err.status_code == status.HTTP_409_CONFLICT:
                raise
            logger.warning(
                "Supabase unavailable during register (%s) — using in-memory user store for %s",
                http_err.detail,
                normalized_email,
            )
        except Exception as db_err:
            logger.warning(
                "Supabase unavailable during register (%s) — using in-memory user store for %s",
                db_err,
                normalized_email,
            )

        # In-memory fallback path
        if normalized_email in self._fallback_users:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists. Please sign in.",
            )

        now_iso = datetime.now(timezone.utc).isoformat()
        user_record = {
            "id": str(uuid.uuid4()),
            "name": name.strip(),
            "email": normalized_email,
            "password_hash": pw_hash,
            "picture": None,
            "created_at": now_iso,
            "updated_at": now_iso,
            "last_login_at": now_iso,
        }
        self._fallback_users[normalized_email] = user_record
        return user_record

    def authenticate_user(self, email: str, password: str) -> Dict[str, Any]:
        """
        Authenticate an existing user by email and password.
        Raises 401 Unauthorized on invalid credentials.
        """
        normalized_email = email.strip().lower()
        user: Optional[Dict[str, Any]] = None
        using_fallback = False

        try:
            user = self.user_repo.get_by_email(normalized_email)
        except Exception as db_err:
            logger.warning(
                "Supabase unavailable during login (%s) — checking in-memory store for %s",
                db_err,
                normalized_email,
            )
            using_fallback = True
            user = self._fallback_users.get(normalized_email)

        if not user and not using_fallback:
            user = self._fallback_users.get(normalized_email)
            if user:
                using_fallback = True

        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password.",
            )

        stored_hash = user.get("password_hash")
        if not stored_hash:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="This account has no password set. Please register a new account.",
            )

        if not verify_password(password, stored_hash):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password.",
            )

        if using_fallback:
            user["last_login_at"] = datetime.now(timezone.utc).isoformat()
            return user

        try:
            updated = self.user_repo.update_last_login(str(user["id"]))
            return updated or user
        except Exception as db_err:
            logger.warning("Failed to update last_login_at for %s: %s", normalized_email, db_err)
            return user

    def get_user_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Look up a user by ID for refresh token validation."""
        try:
            user = self.user_repo.get_by_id(user_id)
            if user:
                return user
        except Exception:
            pass

        for u in self._fallback_users.values():
            if str(u.get("id")) == str(user_id):
                return u
        return None

    def verify_google_credential(self, credential: str) -> Dict[str, Any]:
        """Verify Google OAuth ID Token credential and extract user profile."""
        try:
            transport = google_requests.Request()
            audience = settings.GOOGLE_CLIENT_ID if settings.GOOGLE_CLIENT_ID else None
            payload = id_token.verify_oauth2_token(
                credential,
                transport,
                audience=audience,
                clock_skew_in_seconds=10,
            )
            google_id = payload.get("sub")
            email = payload.get("email")
            name = payload.get("name") or (email.split("@")[0] if email else "User")
            picture = payload.get("picture")
            if not google_id or not email:
                raise ValueError("Google ID token missing sub or email claims")
            return {
                "google_id": google_id,
                "email": email.strip().lower(),
                "name": name,
                "picture": picture,
            }
        except ValueError as err:
            logger.warning("Google ID token verification failed: %s", err)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"Google authentication failed: {str(err)}",
            )
        except Exception as err:
            logger.error("Unexpected error verifying Google credential: %s", err, exc_info=True)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Could not verify Google ID token with identity provider.",
            )

    def authenticate_google_user(self, credential: str) -> Dict[str, Any]:
        """Verify Google token and load/create user in Supabase (with in-memory fallback)."""
        g_data = self.verify_google_credential(credential)
        email = g_data["email"]
        google_id = g_data["google_id"]
        name = g_data["name"]
        picture = g_data["picture"]

        try:
            user = self.user_repo.get_by_email(email)
            if user:
                updated = self.user_repo.update_last_login(str(user["id"]))
                return updated or user
            return self.user_repo.create_user(
                name=name,
                email=email,
                password_hash="",
                picture=picture,
            )
        except Exception as db_err:
            logger.warning(
                "Supabase unavailable during Google login (%s) — using verified Google profile for %s",
                db_err, email,
            )
            existing = self._fallback_users.get(email)
            if existing:
                existing["last_login_at"] = datetime.now(timezone.utc).isoformat()
                return existing
            now_iso = datetime.now(timezone.utc).isoformat()
            record = {
                "id": google_id,
                "name": name,
                "email": email,
                "picture": picture,
                "created_at": now_iso,
                "last_login_at": now_iso,
            }
            self._fallback_users[email] = record
            return record
