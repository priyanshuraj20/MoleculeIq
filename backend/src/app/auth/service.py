"""
app/auth/service.py

Service layer for Google OAuth verification and user authentication business logic.
"""

import logging
from typing import Dict, Any, Optional
from google.oauth2 import id_token
from google.auth.transport import requests as google_requests
from fastapi import HTTPException, status
from app.core.config import settings
from app.infrastructure.database.user_repository import UserRepository

logger = logging.getLogger(__name__)


class AuthService:
    """Handles Google token verification and Supabase PostgreSQL user persistence."""

    def __init__(self, user_repo: Optional[UserRepository] = None):
        self.user_repo = user_repo or UserRepository()

    def verify_google_credential(self, credential: str) -> Dict[str, Any]:
        """
        Verify the raw Google OAuth ID Token credential using google-auth library.
        Validates token signature, expiration, and audience (GOOGLE_CLIENT_ID).
        Extracts google_id (sub), email, name, and picture.
        """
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
            name = payload.get("name") or email.split("@")[0]
            picture = payload.get("picture")

            if not google_id or not email:
                raise ValueError("Google ID token missing sub or email claims")

            return {
                "google_id": google_id,
                "email": email,
                "name": name,
                "picture": picture,
            }

        except ValueError as err:
            logger.warning("Google ID token verification failed: %s", err)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"Google authentication failed: {str(err)}"
            )
        except Exception as err:
            logger.error("Unexpected error verifying Google credential: %s", err, exc_info=True)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Could not verify Google ID token with identity provider."
            )

    def authenticate_google_user(self, credential: str) -> Dict[str, Any]:
        """
        1. Verify Google credential cryptographically.
        2. Persist/update user in Supabase PostgreSQL if reachable.
        3. If Supabase is paused/unreachable (e.g. DNS Errno -2), gracefully
           return the verified Google profile so login never fails.
        """
        google_data = self.verify_google_credential(credential)
        google_id = google_data["google_id"]
        email = google_data["email"]
        name = google_data["name"]
        picture = google_data["picture"]

        try:
            user = self.user_repo.get_by_google_id(google_id)
            if not user:
                user = self.user_repo.get_by_email(email)

            if user:
                lookup_key = user.get("google_id") or google_id
                updated_user = self.user_repo.update_last_login(lookup_key)
                return updated_user or user
            else:
                return self.user_repo.create_user(
                    google_id=google_id,
                    name=name,
                    email=email,
                    picture=picture,
                )
        except Exception as db_err:
            logger.warning(
                "Supabase user persistence unavailable (%s) — proceeding with verified Google profile for %s",
                db_err, email
            )
            return {
                "id": google_id,
                "google_id": google_id,
                "name": name,
                "email": email,
                "picture": picture,
            }
