"""Local account authentication using PBKDF2 hashes and expiring opaque bearer tokens."""
import hashlib
import hmac
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, EmailStr, Field
from app.core.database import DEFAULT_CATEGORIES, db

router = APIRouter(prefix="/v1/auth", tags=["authentication"])
bearer = HTTPBearer(auto_error=False)
ITERATIONS = 600_000


class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=10, max_length=256)


def password_hash(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ITERATIONS)
    return f"pbkdf2_sha256${ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, count, salt, actual = stored.split("$")
        if scheme != "pbkdf2_sha256":
            return False
        computed = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(count))
        return hmac.compare_digest(computed, bytes.fromhex(actual))
    except (ValueError, TypeError):
        return False


def issue_token(connection, user_id: int) -> dict:
    raw = secrets.token_urlsafe(40)
    hashed = hashlib.sha256(raw.encode()).hexdigest()
    expiry = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat()
    connection.execute("INSERT INTO sessions(token_hash,user_id,expires_at) VALUES(?,?,?)", (hashed, user_id, expiry))
    return {"access_token": raw, "token_type": "bearer", "expires_at": expiry}


def current_user(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]) -> int:
    if credentials is None:
        raise HTTPException(401, "Authentication required", headers={"WWW-Authenticate": "Bearer"})
    digest = hashlib.sha256(credentials.credentials.encode()).hexdigest()
    with db() as connection:
        session = connection.execute("SELECT user_id, expires_at FROM sessions WHERE token_hash=?", (digest,)).fetchone()
    if session is None or datetime.fromisoformat(session["expires_at"]) <= datetime.now(timezone.utc):
        raise HTTPException(401, "Invalid or expired token")
    return session["user_id"]


@router.post("/register", status_code=201)
def register(data: Credentials):
    with db() as connection:
        try:
            cursor = connection.execute(
                "INSERT INTO users(email,password_hash) VALUES(?,?)",
                (str(data.email).lower(), password_hash(data.password)),
            )
        except sqlite3.IntegrityError as exc:
            raise HTTPException(409, "Email already registered") from exc
        user_id = cursor.lastrowid
        connection.executemany(
            "INSERT INTO categories(user_id,name) VALUES(?,?)",
            [(user_id, name) for name in DEFAULT_CATEGORIES],
        )
        return issue_token(connection, user_id)


@router.post("/login")
def login(data: Credentials):
    with db() as connection:
        user = connection.execute("SELECT * FROM users WHERE email=?", (str(data.email).lower(),)).fetchone()
        if user is None or not verify_password(data.password, user["password_hash"]):
            raise HTTPException(401, "Invalid credentials")
        return issue_token(connection, user["id"])


@router.post("/logout")
def logout(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
           user_id: Annotated[int, Depends(current_user)]):
    digest = hashlib.sha256(credentials.credentials.encode()).hexdigest()
    with db() as connection:
        connection.execute("DELETE FROM sessions WHERE user_id=? AND token_hash=?", (user_id, digest))
    return {"status": "signed_out"}
