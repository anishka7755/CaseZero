from collections import defaultdict
from datetime import timedelta, datetime, timezone
import os
import secrets
import string
import time
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field, field_validator
from fastapi.security import OAuth2PasswordRequestForm
from jose import jwt
from dotenv import load_dotenv
from deps import db_dependency, bcrypt_context, get_current_user
from models import User

load_dotenv()

router = APIRouter(
    prefix='/auth',
    tags=['auth']
)

_AUTH_RATE_LIMIT = 20
_AUTH_RATE_WINDOW = 60.0
_auth_ip_hits: dict[str, list[float]] = defaultdict(list)


def rate_limit_auth(request: Request) -> None:
    ip = request.client.host if request.client else "unknown"
    now = time.monotonic()
    hits = [t for t in _auth_ip_hits[ip] if now - t < _AUTH_RATE_WINDOW]
    if len(hits) >= _AUTH_RATE_LIMIT:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many authentication attempts. Please wait a minute.",
        )
    hits.append(now)
    _auth_ip_hits[ip] = hits

SECRET_KEY = os.getenv("AUTH_SECRET_KEY")
ALGORITHM = os.getenv("AUTH_ALGORITHM")

class UserCreateRequest(BaseModel):
    username: str = Field(min_length=3, max_length=32, pattern=r"^[A-Za-z0-9_]+$")
    password: str = Field(min_length=8, max_length=72)  # bcrypt ignores bytes past 72

class Token(BaseModel):
    access_token: str
    token_type: str
    detective_name: str | None = None
    avatar_id: str | None = None
    profile_complete: int


def authenticate_user(username: str, password: str, db):
    user = db.query(User).filter(User.username == username).first()
    if not user:
        return False
    if not bcrypt_context.verify(password, user.hashed_password):
        return False
    return user

def create_access_token(username: str, user_id: int, expires_delta: timedelta):
    encode = {'sub': username, 'id': user_id}
    expires = datetime.now(timezone.utc) + expires_delta
    encode.update({'exp': expires})
    return jwt.encode(encode, SECRET_KEY, algorithm=ALGORITHM)

@router.post("/", status_code=status.HTTP_201_CREATED, dependencies=[Depends(rate_limit_auth)])
async def create_user(db: db_dependency, create_user_request: UserCreateRequest):
    existing = db.query(User).filter(User.username == create_user_request.username).first()
    if existing:
        raise HTTPException(status_code=400, detail="Username already taken.")
    create_user_model = User(
        username=create_user_request.username,
        hashed_password=bcrypt_context.hash(create_user_request.password)
    )
    db.add(create_user_model)
    db.commit()

@router.post('/token', response_model=Token, dependencies=[Depends(rate_limit_auth)])
async def login_for_access_token(form_data: Annotated[OAuth2PasswordRequestForm, Depends()], db: db_dependency):
    user = authenticate_user(form_data.username, form_data.password, db)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Could not validate user")
    token = create_access_token(user.username, user.id, timedelta(hours=12))

    return {
        'access_token': token,
        'token_type': 'bearer',
        'detective_name': user.detective_name,
        'avatar_id': user.avatar_id,
        'profile_complete': user.profile_complete
    }


DEMO_DETECTIVE_NAMES = [
    "Inspector Hayes",
    "Agent Mercer",
    "Detective Solis",
    "Inspector Kane",
    "Agent Vera",
    "Detective Sato",
]
DEMO_AVATARS = ["🕵️", "🎩", "🗡️", "🔦", "🧥", "📷"]


@router.post('/demo', response_model=Token, dependencies=[Depends(rate_limit_auth)])
async def demo_guest_login(db: db_dependency):
    alphabet = string.ascii_lowercase + string.digits
    guest_username = None
    for _ in range(10):
        candidate = "guest_" + "".join(secrets.choice(alphabet) for _ in range(6))
        if not db.query(User).filter(User.username == candidate).first():
            guest_username = candidate
            break
    if not guest_username:
        raise HTTPException(status_code=500, detail="Could not allocate guest session")

    random_pw = secrets.token_urlsafe(24)
    guest_user = User(
        username=guest_username,
        hashed_password=bcrypt_context.hash(random_pw),
        detective_name=secrets.choice(DEMO_DETECTIVE_NAMES),
        avatar_id=secrets.choice(DEMO_AVATARS),
        profile_complete=1,
    )
    db.add(guest_user)
    db.commit()
    db.refresh(guest_user)

    token = create_access_token(guest_user.username, guest_user.id, timedelta(hours=12))
    return {
        'access_token': token,
        'token_type': 'bearer',
        'detective_name': guest_user.detective_name,
        'avatar_id': guest_user.avatar_id,
        'profile_complete': guest_user.profile_complete,
    }

class ProfileUpdateRequest(BaseModel):
    detective_name: str = Field(min_length=2, max_length=30)
    avatar_id: str = Field(min_length=1, max_length=32)

    @field_validator("detective_name")
    @classmethod
    def strip_name(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 2:
            raise ValueError("detective_name must be at least 2 characters")
        return v

@router.patch("/profile")
async def update_profile(
    request: ProfileUpdateRequest,
    db: db_dependency,
    current_user: dict = Depends(get_current_user)
):
    user = db.query(User).filter(User.id == current_user['id']).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.detective_name = request.detective_name
    user.avatar_id = request.avatar_id
    user.profile_complete = 1
    db.commit()
    return {
        "detective_name": user.detective_name,
        "avatar_id": user.avatar_id,
        "profile_complete": user.profile_complete
    }

@router.get("/me")
async def get_me(db: db_dependency, current_user: dict = Depends(get_current_user)):
    user = db.query(User).filter(User.id == current_user['id']).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return {
        "username": user.username,
        "detective_name": user.detective_name,
        "avatar_id": user.avatar_id,
        "profile_complete": user.profile_complete,
        "rating": user.rating,
        "cases_solved": user.cases_solved,
        "cases_failed": user.cases_failed
    }