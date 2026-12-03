import sys
from pathlib import Path

# make backend modules available to this script
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from database import SessionLocal
from models import SpecialistGroup, Category

category_groups = {
    "IT problemos": "IT priežiūros grupė",
    "Elektros ir apšvietimo problemos": "Elektros priežiūros grupė",
    "Įranga ir prietaisai": "Įrangos priežiūros grupė",
    "Pastatų priežiūra ir remontas": "Pastatų priežiūros grupė",
    "Šildymas ir vėdinimas": "Šildymo ir vėdinimo grupė"
}

db = SessionLocal()

try:
    for category_name, group_name in category_groups.items():

        group = db.query(SpecialistGroup).filter_by(
            name=group_name
        ).first()

        if group is None:
            group = SpecialistGroup(name=group_name)
            db.add(group)
            db.flush()

        category = db.query(Category).filter_by(
            name=category_name
        ).first()

        if category is None:
            category = Category(
                name=category_name,
                group_id=group.id
            )
            db.add(category)
        else:
            category.group_id = group.id

    db.commit()
    print("Categories and specialist groups created!")

except Exception:
    db.rollback()
    raise

finally:
    db.close()
