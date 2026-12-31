"""
Security Module - JWT Authentication, Password Hashing, and Field Encryption
"""

import base64
import hashlib
import os
from datetime import datetime, timedelta
from typing import Any

# Load environment variables
from cryptography.fernet import Fernet, InvalidToken
from dotenv import load_dotenv
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from pydantic import BaseModel
from sqlalchemy.orm import Session

from .db import SessionLocal
from .models import User

load_dotenv()

SECRET_KEY = os.getenv("JWT_SECRET_KEY", "super-secret-key-change-in-production")
ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", 30))

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    user_id: int | None = None


def _get_fernet() -> Fernet:
    raw_secret = (
        os.getenv("FIELD_ENCRYPTION_KEY")
        or os.getenv("ENCRYPTION_KEY")
        or SECRET_KEY
    ).encode("utf-8")
    try:
        Fernet(raw_secret)
        key = raw_secret
    except Exception:
        key = base64.urlsafe_b64encode(hashlib.sha256(raw_secret).digest())
    return Fernet(key)


def encrypt_sensitive(value: str | None) -> str | None:
    """Encrypt sensitive string data for storage."""
    if value is None or value == "":
        return value
    token = _get_fernet().encrypt(value.encode("utf-8")).decode("utf-8")
    return f"enc::{token}"


def decrypt_sensitive(value: str | None) -> str | None:
    """Decrypt sensitive string data; returns original value if unencrypted/legacy."""
    if value is None or value == "":
        return value
    raw = value[5:] if value.startswith("enc::") else value
    try:
        return _get_fernet().decrypt(raw.encode("utf-8")).decode("utf-8")
    except (InvalidToken, ValueError):
        return value


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain password against a hashed password."""
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    """Hash a password."""
    return pwd_context.hash(password)


def create_access_token(data: dict, expires_delta: timedelta | None = None) -> str:
    """Create a JWT access token."""
    to_encode = data.copy()
    expire = datetime.utcnow() + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


def verify_token(token: str) -> TokenData:
    """Verify and decode a JWT token."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id: int | None = payload.get("sub")
        if user_id is None:
            raise credentials_exception
        token_data = TokenData(user_id=int(user_id))
    except JWTError:
        raise credentials_exception
    return token_data


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_db_for_auth() -> Session:
    """Get a database session for authentication (creates new session)."""
    return SessionLocal()


async def get_current_user(
    token: str = Depends(oauth2_scheme), db: Session = Depends(get_db_for_auth)
) -> User:
    """Get current authenticated user from JWT token."""
    token_data = verify_token(token)

    user = db.query(User).filter(User.id == token_data.user_id).first()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Inactive user",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user


async def get_current_active_user(
    current_user: User = Depends(get_current_user),
) -> User:
    """Get current active user (additional check)."""
    if not current_user.is_active:
        raise HTTPException(status_code=400, detail="Inactive user")
    return current_user


# ===================== Rate Limiting Helpers =====================


class RateLimiter:
    """Simple in-memory rate limiter (use Redis in production)."""

    def __init__(self) -> None:
        self.requests: dict[str, list[float]] = {}

    def is_allowed(self, key: str, limit: int, window: int) -> bool:
        """Check if request is allowed."""
        import time

        now = time.time()
        if key not in self.requests:
            self.requests[key] = []

        self.requests[key] = [t for t in self.requests[key] if now - t < window]

        if len(self.requests[key]) >= limit:
            return False

        self.requests[key].append(now)
        return True

    def get_remaining(self, key: str, limit: int, window: int) -> int:
        """Get remaining requests in window."""
        import time

        now = time.time()
        if key not in self.requests:
            return limit

        self.requests[key] = [t for t in self.requests[key] if now - t < window]
        return max(0, limit - len(self.requests[key]))


# Global rate limiter instance
rate_limiter = RateLimiter()


def rate_limit(limit: int = 100, window: int = 60, key_func: Any = None):
    """Dependency for rate limiting."""

    async def limiter(request: Request, user: User = Depends(get_current_user)) -> User:
        if key_func:
            key = key_func(request, user)
        else:
            key = f"user:{user.id}"

        if not rate_limiter.is_allowed(key, limit, window):
            rate_limiter.get_remaining(key, limit, window)
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded. Try again later.",
                headers={"Retry-After": str(window)},
            )
        return user

    return limiter
