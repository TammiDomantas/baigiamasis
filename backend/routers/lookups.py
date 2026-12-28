from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from dependencies import get_db, require_specialist_or_admin
from models import (
    Category, Priority, Status, SpecialistGroup,
    Ticket, User, GroupMembership
)
from schemas import (
    CategoryResponse, PriorityResponse,
    StatusResponse, SpecialistResponse, GroupResponse
)
from ticket_service import build_tickets_query

router = APIRouter()


# retrieve available categories
@router.get("/categories", response_model=list[CategoryResponse])
def list_categories(
    include_inactive: bool = False,
    db: Session = Depends(get_db),
    user: User = Depends(require_specialist_or_admin)
):
    # retrieve active categories with active specialist groups
    query = db.query(Category).join(Category.group)
    if not include_inactive:
        query = query.filter(
            Category.is_active == True,
            SpecialistGroup.is_active == True
        )
    categories = query.order_by(Category.category_name).all()

    # prepare category response
    return [
        {
            "category_id": category.category_id,
            "category_name": category.category_name,
            "description": category.description,
            "default_group_id": category.default_group_id,
            "default_group_name": category.group.group_name
        }
        for category in categories
    ]


# retrieve available priorities
@router.get("/priorities", response_model=list[PriorityResponse])
def list_priorities(
    include_inactive: bool = False,
    db: Session = Depends(get_db),
    user: User = Depends(require_specialist_or_admin)
):
    # retrieve active priorities
    query = db.query(Priority)
    if not include_inactive:
        query = query.filter(Priority.is_active == True)
    priorities = query.order_by(Priority.level).all()
    
    return [
        {
            "priority_id": priority.priority_id,
            "priority_name": priority.priority_name,
            "level": priority.level
        }
        for priority in priorities
    ]


# retrieve available ticket statuses
@router.get("/statuses", response_model=list[StatusResponse])
def list_statuses(
    db: Session = Depends(get_db),
    user: User = Depends(require_specialist_or_admin)
):
    statuses = (
        db.query(Status)
        .filter(
            Status.status_name.in_([
                "new",
                "assigned",
                "in_progress",
                "solved",
                "closed"
            ])
        )
        .order_by(Status.status_id)
        .all()
    )

    return statuses


# retrieve specialists for ticket filtering
@router.get("/specialists", response_model=list[SpecialistResponse])
def list_filter_specialists(
    group_id: int | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(require_specialist_or_admin)
):
    # retrieve accessible tickets
    query = build_tickets_query(db, user)

    # optionally filter by responsible group
    if group_id is not None:
        query = query.filter(Ticket.group_id == group_id)

    # retrieve IDs of specialists assigned to accessible tickets
    specialist_ids = (
        query.filter(Ticket.assigned_specialist_id.is_not(None))
        .with_entities(Ticket.assigned_specialist_id)
    )

    specialists = (
        db.query(User)
        .filter(User.user_id.in_(specialist_ids))
        .order_by(User.full_name)
        .all()
    )

    return [
        {
            "user_id": specialist.user_id,
            "full_name": specialist.full_name
        }
        for specialist in specialists
    ]

# retrieve specialist groups for ticket filtering
@router.get("/groups", response_model=list[GroupResponse])
def list_filter_groups(
    db: Session = Depends(get_db),
    user: User = Depends(require_specialist_or_admin)
):
    query = db.query(SpecialistGroup)

    # specialists can only access their active groups
    if user.role.role_name == "specialist":
        query = query.join(
            GroupMembership,
            GroupMembership.group_id == SpecialistGroup.group_id
        ).filter(
            GroupMembership.user_id == user.user_id,
            SpecialistGroup.is_active == True
        )

    return query.order_by(SpecialistGroup.group_name).all()