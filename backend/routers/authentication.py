from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from auth import verify_password, create_access_token
from dependencies import get_db, get_current_user
from models import User
from schemas import LoginRequest, TokenResponse, UserResponse

router = APIRouter()


@router.post("/login", response_model=TokenResponse)
def login(
    login_data: LoginRequest,
    db: Session = Depends(get_db)
):
    # find user by email
    user = db.query(User).filter_by(
        email=login_data.email.strip().lower(),
        is_active=True
    ).first()

    # verify credentials
    if user is None or not verify_password(
        login_data.password,
        user.password_hash
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    if user.role.role_name not in ("user", "specialist", "admin"):
        raise HTTPException(
            status_code=403,
            detail="Access denied"
        )

    # generate auth token
    return {
        "access_token": create_access_token(user.user_id),
        "token_type": "bearer"
    }


# return information about authenticated user
@router.get("/me", response_model=UserResponse)
def get_me(
    user: User = Depends(get_current_user)
):
    return {
        "user_id": user.user_id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role.role_name
    }
