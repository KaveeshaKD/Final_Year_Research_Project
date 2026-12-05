"""Staff sign-in for the web app.

Passwords are stored as PBKDF2-SHA256 hashes. After signing in, the web app sends a signed
token (HMAC-SHA256, expires after TOKEN_HOURS) as `Authorization: Bearer <token>` with every
staff request. Changing a password or disabling an account ends that person's sessions.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import config
from .db import SessionLocal, Staff, get_db

router = APIRouter(tags=["Staff sign-in"])
ITERATIONS = 240_000


# ------------------------------ passwords and tokens ------------------------------
def hash_password(pw: str) -> str:
    salt = secrets.token_bytes(16)
    h = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, ITERATIONS)
    return f"pbkdf2_sha256${ITERATIONS}${salt.hex()}${h.hex()}"


def check_password(pw: str, stored: str) -> bool:
    try:
        _, n, salt, h = stored.split("$")
        got = hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), int(n))
        return hmac.compare_digest(got.hex(), h)
    except ValueError:
        return False


def _secret() -> bytes:
    if config.SECRET_KEY:
        return config.SECRET_KEY.encode()
    f = config.ROOT / ".secret_key"
    if not f.exists():
        f.write_text(secrets.token_urlsafe(48))
    return f.read_text().strip().encode()


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def make_token(s: Staff) -> str:
    body = _b64(json.dumps({"u": s.username, "v": s.token_version,
                            "exp": int(time.time() + config.TOKEN_HOURS * 3600)}).encode())
    sig = _b64(hmac.new(_secret(), body.encode(), hashlib.sha256).digest())
    return f"{body}.{sig}"


def read_token(token: str) -> dict | None:
    try:
        body, sig = token.split(".")
        good = _b64(hmac.new(_secret(), body.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(sig, good):
            return None
        data = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        return data if data["exp"] > time.time() else None
    except (ValueError, KeyError):
        return None


def current_staff(authorization: str | None = Header(None), db: Session = Depends(get_db)) -> Staff:
    """Dependency for staff-only endpoints."""
    token = authorization[7:] if authorization and authorization.lower().startswith("bearer ") else ""
    data = read_token(token) if token else None
    s = db.scalar(select(Staff).where(Staff.username == data["u"])) if data else None
    if not s or not s.active or s.token_version != data["v"]:
        raise HTTPException(401, "Please sign in to the staff web app", headers={"WWW-Authenticate": "Bearer"})
    return s


def optional_staff(authorization: str | None = Header(None), db: Session = Depends(get_db)) -> Staff | None:
    try:
        return current_staff(authorization, db)
    except HTTPException:
        return None


def admin_only(s: Staff = Depends(current_staff)) -> Staff:
    if s.role != "Admin":
        raise HTTPException(403, "Only an administrator can manage staff accounts")
    return s


def ensure_admin() -> None:
    """Create the first administrator when there are no staff accounts.

    The password is ADMIN_PASSWORD from .env, or a random one that is shown once in the server
    window and saved in backend/first-admin-password.txt (git-ignored)."""
    with SessionLocal() as db:
        if db.scalar(select(func.count()).select_from(Staff)):
            return
        password = config.ADMIN_PASSWORD or secrets.token_urlsafe(9)
        db.add(Staff(username=config.ADMIN_USERNAME.lower(), full_name="Administrator", role="Admin",
                     password_hash=hash_password(password)))
        db.commit()
        if not config.ADMIN_PASSWORD:
            note = config.ROOT / "first-admin-password.txt"
            lines = ["Staff web app first sign-in", f"username: {config.ADMIN_USERNAME.lower()}", f"password: {password}",
                     "Change it after signing in (sidebar > Change password), then delete this file."]
            note.write_text("\n".join(lines) + "\n")
            print(f"\n  First staff sign-in: {config.ADMIN_USERNAME.lower()} / {password}  (also saved in {note})\n", flush=True)


# ------------------------------ API ------------------------------
class LoginIn(BaseModel):
    username: str
    password: str


class StaffOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    username: str
    full_name: str
    role: str
    active: bool
    last_login: datetime | None


class LoginOut(BaseModel):
    token: str
    expires_in: int
    staff: StaffOut


class PasswordIn(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=128)


class StaffCreate(BaseModel):
    username: str = Field(min_length=3, max_length=60, pattern=r"^[A-Za-z0-9._-]+$")
    full_name: str = Field(min_length=1, max_length=120)
    role: Literal["Admin", "Staff"] = "Staff"
    password: str = Field(min_length=8, max_length=128)


class StaffUpdate(BaseModel):
    full_name: str | None = Field(None, min_length=1, max_length=120)
    role: Literal["Admin", "Staff"] | None = None
    active: bool | None = None
    password: str | None = Field(None, min_length=8, max_length=128)


@router.post("/auth/login", response_model=LoginOut)
def login(body: LoginIn, db: Session = Depends(get_db)):
    s = db.scalar(select(Staff).where(Staff.username == body.username.strip().lower()))
    if not s or not s.active or not check_password(body.password, s.password_hash):
        time.sleep(0.4)  # slows down password guessing
        raise HTTPException(401, "Wrong username or password")
    s.last_login = datetime.now(timezone.utc)
    db.commit()
    return {"token": make_token(s), "expires_in": int(config.TOKEN_HOURS * 3600), "staff": s}


@router.get("/auth/me", response_model=StaffOut)
def me(s: Staff = Depends(current_staff)):
    return s


@router.post("/auth/password", response_model=LoginOut, summary="Change your own password (signs out other sessions)")
def change_password(body: PasswordIn, s: Staff = Depends(current_staff), db: Session = Depends(get_db)):
    if not check_password(body.current_password, s.password_hash):
        raise HTTPException(400, "Current password is wrong")
    s.password_hash = hash_password(body.new_password)
    s.token_version += 1
    db.commit()
    return {"token": make_token(s), "expires_in": int(config.TOKEN_HOURS * 3600), "staff": s}


@router.get("/staff/users", response_model=list[StaffOut])
def list_staff(_: Staff = Depends(admin_only), db: Session = Depends(get_db)):
    return db.scalars(select(Staff).order_by(Staff.full_name)).all()


@router.post("/staff/users", response_model=StaffOut, status_code=201)
def add_staff(body: StaffCreate, _: Staff = Depends(admin_only), db: Session = Depends(get_db)):
    name = body.username.lower()
    if db.scalar(select(Staff).where(Staff.username == name)):
        raise HTTPException(409, f"The username {name} is already taken")
    s = Staff(username=name, full_name=body.full_name.strip(), role=body.role, password_hash=hash_password(body.password))
    db.add(s)
    db.commit()
    return s


@router.patch("/staff/users/{username}", response_model=StaffOut)
def update_staff(username: str, body: StaffUpdate, me_: Staff = Depends(admin_only), db: Session = Depends(get_db)):
    s = db.scalar(select(Staff).where(Staff.username == username.lower()))
    if not s:
        raise HTTPException(404, "Staff account not found")
    if s.pk == me_.pk and (body.active is False or body.role == "Staff"):
        raise HTTPException(409, "You cannot disable your own account or remove your own admin rights")
    if body.full_name:
        s.full_name = body.full_name.strip()
    if body.role:
        s.role = body.role
    if body.active is not None and body.active != s.active:
        s.active = body.active
        s.token_version += 1
    if body.password:
        s.password_hash = hash_password(body.password)
        s.token_version += 1
    db.commit()
    return s
