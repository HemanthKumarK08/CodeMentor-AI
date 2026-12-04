from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.user import User
from app.schemas.user import UserResponse, UserUpdate, PasswordChangeRequest
from app.schemas.auth import MessageResponse
from app.api.deps import get_current_user
from app.core.security import verify_password, hash_password

router = APIRouter(prefix="/users", tags=["Users"])


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get current user profile",
)
def get_user_profile(
    current_user: User = Depends(get_current_user),
):
    """
    Retrieves the authenticated user's profile information.
    Ensures that only the authenticated user's details are returned.
    """
    return UserResponse.model_validate(current_user)


@router.put(
    "/me",
    response_model=UserResponse,
    summary="Update current user profile",
)
def update_user_profile(
    user_in: UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Updates the authenticated user's profile.
    Only permitted fields (full_name, email) can be updated.
    Protected fields such as role, status, and ID cannot be modified.
    """
    # Email update with uniqueness validation
    if user_in.email is not None:
        new_email = str(user_in.email).lower().strip()
        if new_email != current_user.email.lower().strip():
            existing = (
                db.query(User)
                .filter(User.email == new_email, User.id != current_user.id)
                .first()
            )
            if existing:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="An account with this email address already exists.",
                )
            current_user.email = new_email

    # Name update
    if user_in.full_name is not None:
        clean_name = user_in.full_name.strip()
        current_user.full_name = clean_name if clean_name else None

    db.commit()
    db.refresh(current_user)
    return UserResponse.model_validate(current_user)


@router.put(
    "/me/password",
    response_model=MessageResponse,
    summary="Change current user password",
)
def change_user_password(
    password_data: PasswordChangeRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Changes the authenticated user's password.
    Requires verifying the current password first.
    Hashes the new password using Argon2id before storing.
    """
    if not verify_password(password_data.current_password, current_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )

    # Update with Argon2id hash
    current_user.hashed_password = hash_password(password_data.new_password)
    db.commit()

    return MessageResponse(
        message="Password successfully updated.",
        success=True,
    )
