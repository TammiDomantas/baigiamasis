import sys
from pathlib import Path
from getpass import getpass
from pwdlib import PasswordHash

# make backend modules available to this script
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from database import SessionLocal
from models import User, Role, SpecialistGroup, GroupMembership

# password hashing
password_hash = PasswordHash.recommended()

db = SessionLocal()

try:
    # enter account information
    email = input("Email: ").strip().lower()
    full_name = input("Full name: ").strip()
    role_name = input("Role (user/specialist/admin): ").strip().lower()

    if not email or not full_name:
        raise ValueError("Email and full name are required.")

    if role_name not in ("user", "specialist", "admin"):
        raise ValueError("Invalid role.")

    # check if user already exists
    existing_user = db.query(User).filter_by(
        email=email
    ).first()

    if existing_user is not None:
        raise ValueError("User already exists.")

    # find selected role
    role = db.query(Role).filter_by(
        role_name=role_name
    ).first()

    if role is None:
        raise RuntimeError("Role not found. Run seed_data.py first.")

    # create password
    password = getpass("Enter password: ")

    if len(password) < 8:
        raise ValueError("Password must contain at least 8 characters.")

    # create user
    user = User(
        email=email,
        full_name=full_name,
        password_hash=password_hash.hash(password),
        role_id=role.role_id,
        is_active=True
    )

    db.add(user)
    db.flush()

    # assign specialist to a group
    if role_name == "specialist":

        groups = db.query(SpecialistGroup).filter_by(
            is_active=True
        ).all()

        print("\nAvailable specialist groups:")

        for group in groups:
            print(f"{group.group_id}: {group.group_name}")

        group_id = int(input("Select group ID: "))

        group = db.query(SpecialistGroup).filter_by(
            group_id=group_id,
            is_active=True
        ).first()

        if group is None:
            raise ValueError("Invalid specialist group.")

        membership = GroupMembership(
            user_id=user.user_id,
            group_id=group.group_id
        )

        db.add(membership)

    db.commit()

    print(f"Account created successfully: {email} ({role_name})")

except Exception:
    db.rollback()
    raise

finally:
    db.close()