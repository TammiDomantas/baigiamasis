from database import SessionLocal
from models import User

db = SessionLocal()

try:
    user = db.query(User).filter_by(
        email="test@example.com"
    ).first()

    if user is None:
        user = User(
            email="test@example.com",
            full_name="Test User",
            password_hash="NOT_A_REAL_PASSWORD_HASH",
            role="user"
        )

        db.add(user)
        db.commit()
        print("Test user created!")
    else:
        print("Test user already exists!")

finally:
    db.close()
