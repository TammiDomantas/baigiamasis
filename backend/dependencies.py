from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from auth import decode_access_token
from database import SessionLocal
from models import User

security = HTTPBearer(auto_error=False)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# retrieve authenticated user
def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"}
        )

    # validate token and retrieve user ID
    user_id = decode_access_token(credentials.credentials)
    user = db.query(User).filter_by(
        user_id=user_id,
        is_active=True
    ).first()

    if user is None:
        raise HTTPException(
            status_code=401,
            detail="User not found or inactive"
        )

    if user.role.role_name not in ("user", "specialist", "admin"):
        raise HTTPException(
            status_code=403,
            detail="Access denied"
        )

    return user


# restrict access to employee accounts
def require_employee(
    user: User = Depends(get_current_user)
):
    if user.role.role_name != "user":
        raise HTTPException(
            status_code=403,
            detail="Employee access required"
        )
    return user


# restrict access to administrator accounts
def require_admin(
    user: User = Depends(get_current_user)
):
    if user.role.role_name != "admin":
        raise HTTPException(
            status_code=403,
            detail="Administrator access required"
        )

    return user


# restrict access to specialists and administrators
def require_specialist_or_admin(
    user: User = Depends(get_current_user)
):
    if user.role.role_name not in ("specialist", "admin"):
        raise HTTPException(
            status_code=403,
            detail="Specialist or administrator access required"
        )

    return user
