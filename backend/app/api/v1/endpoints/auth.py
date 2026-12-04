from datetime import timedelta
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.user import User
from app.schemas.auth import LoginRequest, TokenResponse, RefreshTokenRequest, MessageResponse
from app.schemas.user import UserCreate, UserResponse, UserUpdate, PasswordChangeRequest
from app.services.auth_service import AuthService
from app.core.config import settings
from app.core.security import create_access_token, create_refresh_token, decode_token
from app.core.rate_limit import limiter
from app.api.deps import get_current_user
from app.api.v1.endpoints.users import update_user_profile as users_update_profile, change_user_password as users_change_password

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _set_refresh_cookie(response: Response, refresh_token: str) -> None:
    """Sets the HttpOnly, SameSite refresh token cookie on the HTTP response."""
    response.set_cookie(
        key=settings.REFRESH_COOKIE_NAME,
        value=refresh_token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path="/",
    )


def _clear_refresh_cookie(response: Response) -> None:
    """Clears the refresh token cookie."""
    response.delete_cookie(
        key=settings.REFRESH_COOKIE_NAME,
        path="/",
    )


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new developer account",
)
@limiter.limit("5/minute")
def register(
    request: Request,
    user_in: UserCreate,
    response: Response,
    db: Session = Depends(get_db),
):
    """
    Registers a new developer account, creates an initial session,
    sets an HttpOnly refresh cookie, and returns a short-lived access token.
    """
    user = AuthService.register_user(db, user_in)
    access_token = create_access_token(subject=user.id)
    refresh_token = create_refresh_token(subject=user.id)

    _set_refresh_cookie(response, refresh_token)

    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserResponse.model_validate(user),
    )


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Authenticate developer and obtain tokens",
)
@limiter.limit("10/minute")
def login(
    request: Request,
    login_data: LoginRequest,
    response: Response,
    db: Session = Depends(get_db),
):
    """
    Authenticates developer credentials, sets an HttpOnly refresh cookie,
    and returns a short-lived JWT access token for memory storage.
    """
    user = AuthService.authenticate_user(db, login_data.email, login_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token = create_access_token(subject=user.id)
    refresh_token = create_refresh_token(subject=user.id)

    _set_refresh_cookie(response, refresh_token)

    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserResponse.model_validate(user),
    )


@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="Rotate refresh token and issue a new access token",
)
def refresh_token(
    request: Request,
    response: Response,
    body: Optional[RefreshTokenRequest] = None,
    db: Session = Depends(get_db),
):
    """
    Refreshes an active session using the HttpOnly cookie (or body fallback).
    Enforces refresh token rotation for robust session security.
    """
    token_str = request.cookies.get(settings.REFRESH_COOKIE_NAME)
    if not token_str and body and body.refresh_token:
        token_str = body.refresh_token

    if not token_str:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token is missing. Please log in again.",
        )

    try:
        payload = decode_token(token_str)
    except ValueError as e:
        _clear_refresh_cookie(response)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid refresh token: {str(e)}",
        )

    if payload.get("type") != "refresh":
        _clear_refresh_cookie(response)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type: refresh token expected.",
        )

    user_id = payload.get("sub")
    user = AuthService.get_by_id(db, int(user_id)) if user_id else None
    if not user or not user.is_active:
        _clear_refresh_cookie(response)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User session is no longer active.",
        )

    # Issue new access token and rotate refresh token
    new_access_token = create_access_token(subject=user.id)
    new_refresh_token = create_refresh_token(subject=user.id)
    _set_refresh_cookie(response, new_refresh_token)

    return TokenResponse(
        access_token=new_access_token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserResponse.model_validate(user),
    )


@router.post(
    "/logout",
    response_model=MessageResponse,
    summary="Invalidate session and clear refresh cookie",
)
def logout(response: Response):
    """Clears the refresh token cookie and ends the user's session."""
    _clear_refresh_cookie(response)
    return MessageResponse(message="Successfully logged out.", success=True)


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get authenticated developer profile",
)
def get_me(current_user: User = Depends(get_current_user)):
    """Returns profile information for the currently authenticated developer."""
    return UserResponse.model_validate(current_user)


@router.put(
    "/me",
    response_model=UserResponse,
    summary="Update authenticated developer profile",
)
def update_me(
    user_in: UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Updates profile information for the currently authenticated developer."""
    return users_update_profile(user_in=user_in, db=db, current_user=current_user)


@router.put(
    "/me/password",
    response_model=MessageResponse,
    summary="Change authenticated developer password",
)
def change_my_password(
    password_data: PasswordChangeRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Changes password for the currently authenticated developer."""
    return users_change_password(password_data=password_data, db=db, current_user=current_user)

