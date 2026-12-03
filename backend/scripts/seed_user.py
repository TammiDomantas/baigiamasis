import sys
from pathlib import Path
from getpass import getpass
from pwdlib import PasswordHash

# make backend modules available to this script
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from database import SessionLocal
from models import User, Role

# password hashing
password_hash = PasswordHash.recommended()

db = SessionLocal()

try:
    user = db.query(User).filter_by(
        email="test@example.com"
    ).first()

    if user is None:

        # find employee role
        role = db.query(Role).filter_by(
            role_name="user"
        ).first()

        if role is None:
            raise RuntimeError("User role not found. Run seed_data.py first.")

        # create password for test user
        password = getpass("Enter test user password: ")

        if len(password) < 8:
            raise ValueError("Password must contain at least 8 characters.")

        user = User(
            email="test@example.com",
            full_name="Test User",
            password_hash=password_hash.hash(password),
            role_id=role.role_id,
            is_active=True
        )

        db.add(user)
        db.commit()
        print("Test user created!")
    else:
        print("Test user already exists!")

except Exception:
    db.rollback()
    raise

finally:
    db.close()