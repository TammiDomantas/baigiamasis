import sys
from pathlib import Path

# make backend modules available to this script
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from database import SessionLocal
from models import Role, Priority, Status, SpecialistGroup, Category

# predefined user roles
roles = ["user", "specialist", "admin"]

# predefined priority levels
priorities = {
    "low": 1,
    "medium": 2,
    "high": 3,
    "critical": 4
}

# predefined ticket statuses
statuses = [
    "new",
    "assigned",
    "in_progress",
    "solved",
    "closed",
    "rejected"
]

# categories and their specialist groups
category_groups = {
    "IT problemos": "IT priežiūros grupė",
    "Elektros ir apšvietimo problemos": "Elektros priežiūros grupė",
    "Įranga ir prietaisai": "Įrangos priežiūros grupė",
    "Pastatų priežiūra ir remontas": "Pastatų priežiūros grupė",
    "Šildymas ir vėdinimas": "Šildymo ir vėdinimo grupė"
}

db = SessionLocal()

try:
    # create user roles
    for role_name in roles:

        role = db.query(Role).filter_by(
            role_name=role_name
        ).first()

        if role is None:
            db.add(Role(role_name=role_name))

    # create priority levels
    for priority_name, level in priorities.items():

        priority = db.query(Priority).filter_by(
            priority_name=priority_name
        ).first()

        if priority is None:
            db.add(Priority(
                priority_name=priority_name,
                level=level,
                is_active=True
            ))

    # create ticket statuses
    for status_name in statuses:

        status = db.query(Status).filter_by(
            status_name=status_name
        ).first()

        if status is None:
            db.add(Status(status_name=status_name))

    # create categories and specialist groups
    for category_name, group_name in category_groups.items():

        group = db.query(SpecialistGroup).filter_by(
            group_name=group_name
        ).first()

        if group is None:
            group = SpecialistGroup(
                group_name=group_name,
                is_active=True
            )
            db.add(group)
            db.flush()

        category = db.query(Category).filter_by(
            category_name=category_name
        ).first()

        if category is None:
            category = Category(
                category_name=category_name,
                default_group_id=group.group_id,
                is_active=True
            )
            db.add(category)

    db.commit()

    print("User roles created!")
    print("Priority levels created!")
    print("Ticket statuses created!")
    print("Categories and specialist groups created!")

except Exception:
    db.rollback()
    raise

finally:
    db.close()