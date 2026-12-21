"""Login, registration, and permission checks: FastAPI dependencies and /auth routes."""

from typing import Annotated

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import Session

import problem
import services
from db import get_db
from models import User
from schemas import RegisterIn, Token
from security import (
    DUMMY_HASH,
    create_access_token,
    log_security_event,
    login_limiter,
    password_hash,
    read_access_token,
)

SessionDep = Annotated[Session, Depends(get_db)]
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login", auto_error=False)
router = APIRouter(prefix="/auth", tags=["auth"])


def unauthorized(detail: str) -> HTTPException:
    return HTTPException(401, detail, headers={"WWW-Authenticate": "Bearer"})


def authenticate(db: Session, email: str, password: str) -> User | None:
    normalized = email.strip().lower()
    user = db.scalar(select(User).where(User.email == normalized))
    hashed = user.password_hash if user else DUMMY_HASH
    valid = password_hash.verify(password, hashed)
    return user if user and valid else None


@router.post(
    "/register",
    response_model=Token,
    status_code=201,
    summary="Register a new student account",
    responses=problem.errors(409, 422),
)
def register(data: RegisterIn, db: SessionDep):
    """Create a student profile and user account atomically, returning a JWT."""
    hashed = password_hash.hash(data.password)
    user = services.register_student(db, data.email, data.name, hashed)
    return Token(access_token=create_access_token(user.id))


@router.post(
    "/login",
    response_model=Token,
    summary="Sign in with email and password",
    responses=problem.errors(401, 429),
)
def login(
    request: Request,
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    db: SessionDep,
):
    email = form.username.strip().lower()
    request.state.auth_email = email

    allowed, retry_after = login_limiter.check(email)
    if not allowed:
        request.state.security_logged = True
        log_security_event(
            429, "login_rate_limited", email=email, path=request.url.path
        )
        return problem.problem(
            request,
            429,
            "Too Many Requests",
            detail="Too many failed login attempts. Try again later.",
            type=problem.BASE + "rate-limited",
            headers={"Retry-After": str(retry_after)},
        )

    user = authenticate(db, email, form.password)
    if user is None:
        login_limiter.record_failure(email)
        request.state.security_logged = True
        log_security_event(
            401, "login_failed", email=email, path=request.url.path
        )
        raise unauthorized("Incorrect email or password")

    login_limiter.reset(email)
    return Token(access_token=create_access_token(user.id))


def get_optional_user(
    request: Request,
    token: Annotated[str | None, Depends(oauth2_scheme)],
    db: SessionDep,
) -> User | None:
    if token is None:
        return None
    try:
        user_id = read_access_token(token)
    except jwt.InvalidTokenError:
        raise unauthorized("Invalid or expired token") from None
    user = db.get(User, user_id)
    if user is None:
        raise unauthorized("Invalid or expired token")
    request.state.user_id = user.id
    request.state.auth_email = user.email
    return user


def get_current_user(user: Annotated[User | None, Depends(get_optional_user)]) -> User:
    if user is None:
        raise unauthorized("Not authenticated")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
OptionalUser = Annotated[User | None, Depends(get_optional_user)]


def require_admin(user: CurrentUser) -> User:
    if user.role != "admin":
        raise HTTPException(403, "Admin role required")
    return user


AdminUser = Annotated[User, Depends(require_admin)]


def can_access_student(user: User, student_id: int) -> bool:
    """An administrator sees everyone, a student only themselves."""
    return user.role == "admin" or user.student_id == student_id
