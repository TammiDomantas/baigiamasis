from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from auth import hash_password
from dependencies import get_db, require_admin
from models import (
    User, Role, Ticket, Status, SpecialistGroup, GroupMembership, Category
)
from schemas import (
    UserCreate, UserUpdate, AdminUserResponse, RoleResponse,
    GroupCreate, GroupUpdate, GroupResponse,
    GroupMemberCreate, GroupMemberResponse,
    CategoryUpdate, AdminCategoryResponse
)

router = APIRouter()

# prepare administrator user response
def admin_user_response(user: User):
    return {
        "user_id": user.user_id,
        "email": user.email,
        "full_name": user.full_name,
        "role_id": user.role_id,
        "role": user.role.role_name,
        "is_active": user.is_active,
        "created_at": user.created_at
    }

# prepare administrator category response
def admin_category_response(category: Category):
    return {
        "category_id": category.category_id,
        "category_name": category.category_name,
        "description": category.description,
        "default_group_id": category.default_group_id,
        "default_group_name": category.group.group_name,
        "default_group_is_active": category.group.is_active,
        "is_active": category.is_active
    }

# retrieve available user roles
@router.get("/admin/roles", response_model=list[RoleResponse])
def list_roles(
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):
    roles = (
        db.query(Role)
        .filter(Role.role_name.in_(["user", "specialist", "admin"]))
        .order_by(Role.role_id)
        .all()
    )

    return [
        {
            "role_id": role.role_id,
            "role_name": role.role_name
        }
        for role in roles
    ]

# retrieve all user accounts
@router.get("/admin/users", response_model=list[AdminUserResponse])
def list_users(
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):
    users = (
        db.query(User)
        .order_by(User.full_name)
        .all()
    )

    return [admin_user_response(user) for user in users]

# create a new user account
@router.post(
    "/admin/users",
    response_model=AdminUserResponse,
    status_code=201
)
def create_user(
    user_data: UserCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):
    # normalize user information
    email = user_data.email.strip().lower()
    full_name = user_data.full_name.strip()

    if not full_name:
        raise HTTPException(
            status_code=422,
            detail="Full name cannot be empty"
        )

    # check if email is already registered
    existing_user = db.query(User).filter(
        func.lower(User.email) == email
    ).first()

    if existing_user is not None:
        raise HTTPException(
            status_code=409,
            detail="Email already registered"
        )

    # validate selected role
    role = db.query(Role).filter(
        Role.role_id == user_data.role_id,
        Role.role_name.in_(["user", "specialist", "admin"])
    ).first()

    if role is None:
        raise HTTPException(
            status_code=404,
            detail="Role not found"
        )

    # create user with hashed password
    new_user = User(
        email=email,
        full_name=full_name,
        password_hash=hash_password(user_data.password),
        role_id=role.role_id,
        is_active=True
    )

    # save user account
    db.add(new_user)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="User account could not be created"
        )

    db.refresh(new_user)

    return admin_user_response(new_user)


# update existing user account
@router.patch(
    "/admin/users/{user_id}",
    response_model=AdminUserResponse
)
def update_user(
    user_id: int,
    user_data: UserUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):
    # retrieve selected user
    target_user = db.get(User, user_id)

    if target_user is None:
        raise HTTPException(
            status_code=404,
            detail="User not found"
        )

    # determine updated role
    new_role = target_user.role

    if user_data.role_id is not None:
        new_role = db.query(Role).filter(
            Role.role_id == user_data.role_id,
            Role.role_name.in_(["user", "specialist", "admin"])
        ).first()

        if new_role is None:
            raise HTTPException(
                status_code=404,
                detail="Role not found"
            )

    # prevent administrators from removing their own access
    if target_user.user_id == admin.user_id:
        if (
            user_data.is_active is False
            or new_role.role_name != "admin"
        ):
            raise HTTPException(
                status_code=409,
                detail="Cannot remove your own administrator access"
            )

    # check if specialist is losing specialist access
    if (
        target_user.role.role_name == "specialist"
        and (
            new_role.role_name != "specialist"
            or user_data.is_active is False
        )
    ):
        # check for unfinished assigned tickets
        unfinished_ticket = (
            db.query(Ticket)
            .join(Ticket.status)
            .filter(
                Ticket.assigned_specialist_id == user_id,
                Status.status_name.in_(
                    ["new", "assigned", "in_progress", "solved"]
                )
            )
            .first()
        )

        if unfinished_ticket is not None:
            raise HTTPException(
                status_code=409,
                detail="Specialist still has unfinished assigned tickets"
            )

    # update full name
    if user_data.full_name is not None:
        full_name = user_data.full_name.strip()

        if not full_name:
            raise HTTPException(
                status_code=422,
                detail="Full name cannot be empty"
            )

        target_user.full_name = full_name

    # remove group memberships when leaving specialist role
    if (
        target_user.role.role_name == "specialist"
        and new_role.role_name != "specialist"
    ):
        db.query(GroupMembership).filter(
            GroupMembership.user_id == user_id
        ).delete(synchronize_session=False)

    # update user role
    target_user.role = new_role

    # update account activity
    if user_data.is_active is not None:
        target_user.is_active = user_data.is_active

    # save account changes
    db.commit()
    db.refresh(target_user)

    return admin_user_response(target_user)


# retrieve all specialist groups
@router.get(
    "/admin/groups",
    response_model=list[GroupResponse]
)
def list_groups(
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):
    groups = (
        db.query(SpecialistGroup)
        .order_by(SpecialistGroup.group_name)
        .all()
    )

    return groups


# create a new specialist group
@router.post(
    "/admin/groups",
    response_model=GroupResponse,
    status_code=201
)
def create_group(
    group_data: GroupCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):
    # check if group name is already used
    existing_group = db.query(SpecialistGroup).filter(
        func.lower(SpecialistGroup.group_name)
        == group_data.group_name.lower()
    ).first()

    if existing_group is not None:
        raise HTTPException(
            status_code=409,
            detail="Specialist group already exists"
        )

    # create specialist group
    group = SpecialistGroup(
        group_name=group_data.group_name,
        description=group_data.description,
        is_active=True
    )

    # save specialist group
    db.add(group)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Specialist group could not be created"
        )

    db.refresh(group)

    return group


# update existing specialist group
@router.patch(
    "/admin/groups/{group_id}",
    response_model=GroupResponse
)
def update_group(
    group_id: int,
    group_data: GroupUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):
    # retrieve selected group
    group = db.get(SpecialistGroup, group_id)

    if group is None:
        raise HTTPException(
            status_code=404,
            detail="Specialist group not found"
        )

    # validate new group name
    if group_data.group_name is not None:
        existing_group = db.query(SpecialistGroup).filter(
            func.lower(SpecialistGroup.group_name)
            == group_data.group_name.lower(),
            SpecialistGroup.group_id != group_id
        ).first()

        if existing_group is not None:
            raise HTTPException(
                status_code=409,
                detail="Specialist group name already exists"
            )

    # validate group deactivation
    if group_data.is_active is False and group.is_active:

        # check if active categories depend on this group
        active_category = db.query(Category).filter(
            Category.default_group_id == group_id,
            Category.is_active == True
        ).first()

        if active_category is not None:
            raise HTTPException(
                status_code=409,
                detail="Group has active categories"
            )

        # check for unfinished tickets
        unfinished_ticket = (
            db.query(Ticket)
            .join(Ticket.status)
            .filter(
                Ticket.group_id == group_id,
                Status.status_name.in_(
                    ["new", "assigned", "in_progress", "solved"]
                )
            )
            .first()
        )

        if unfinished_ticket is not None:
            raise HTTPException(
                status_code=409,
                detail="Group still has unfinished tickets"
            )

    # update group name
    if group_data.group_name is not None:
        group.group_name = group_data.group_name

    # update or remove group description
    if "description" in group_data.model_fields_set:
        group.description = group_data.description

    # update group activity
    if group_data.is_active is not None:
        group.is_active = group_data.is_active

    # save group changes
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Specialist group could not be updated"
        )

    db.refresh(group)

    return group


# retrieve specialist group members
@router.get(
    "/admin/groups/{group_id}/members",
    response_model=list[GroupMemberResponse]
)
def list_group_members(
    group_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):
    # check if specialist group exists
    group = db.get(SpecialistGroup, group_id)

    if group is None:
        raise HTTPException(
            status_code=404,
            detail="Specialist group not found"
        )

    # retrieve group members
    members = (
        db.query(User)
        .join(
            GroupMembership,
            GroupMembership.user_id == User.user_id
        )
        .filter(GroupMembership.group_id == group_id)
        .order_by(User.full_name)
        .all()
    )

    return members

# add specialist to group
@router.post(
    "/admin/groups/{group_id}/members",
    response_model=GroupMemberResponse,
    status_code=201
)
def add_group_member(
    group_id: int,
    member_data: GroupMemberCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):
    # retrieve selected group
    group = db.get(SpecialistGroup, group_id)

    if group is None:
        raise HTTPException(
            status_code=404,
            detail="Specialist group not found"
        )

    # prevent adding members to inactive groups
    if not group.is_active:
        raise HTTPException(
            status_code=409,
            detail="Specialist group is inactive"
        )

    # retrieve selected user
    specialist = db.get(User, member_data.user_id)

    if specialist is None:
        raise HTTPException(
            status_code=404,
            detail="User not found"
        )

    # only specialists can belong to specialist groups
    if specialist.role.role_name != "specialist":
        raise HTTPException(
            status_code=409,
            detail="Only specialists can belong to specialist groups"
        )

    # prevent adding inactive specialists
    if not specialist.is_active:
        raise HTTPException(
            status_code=409,
            detail="Specialist account is inactive"
        )

    # check if membership already exists
    existing_membership = db.query(GroupMembership).filter_by(
        user_id=specialist.user_id,
        group_id=group_id
    ).first()

    if existing_membership is not None:
        raise HTTPException(
            status_code=409,
            detail="Specialist is already a group member"
        )

    # create group membership
    membership = GroupMembership(
        user_id=specialist.user_id,
        group_id=group_id
    )

    # save membership
    db.add(membership)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Group membership could not be created"
        )

    db.refresh(specialist)

    return specialist


# remove specialist from group
@router.delete("/admin/groups/{group_id}/members/{user_id}")
def remove_group_member(
    group_id: int,
    user_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):
    # retrieve existing membership
    membership = db.query(GroupMembership).filter_by(
        user_id=user_id,
        group_id=group_id
    ).first()

    if membership is None:
        raise HTTPException(
            status_code=404,
            detail="Group membership not found"
        )

    # check for unfinished tickets assigned to specialist
    unfinished_ticket = (
        db.query(Ticket)
        .join(Ticket.status)
        .filter(
            Ticket.group_id == group_id,
            Ticket.assigned_specialist_id == user_id,
            Status.status_name.in_(
                ["new", "assigned", "in_progress", "solved"]
            )
        )
        .first()
    )

    if unfinished_ticket is not None:
        raise HTTPException(
            status_code=409,
            detail="Specialist still has unfinished tickets in this group"
        )

    # remove group membership
    db.delete(membership)
    db.commit()

    return {
        "message": "Specialist removed from group"
    }


# retrieve all categories for administration
@router.get(
    "/admin/categories",
    response_model=list[AdminCategoryResponse]
)
def list_admin_categories(
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):
    # retrieve active and inactive categories
    categories = (
        db.query(Category)
        .order_by(Category.category_name)
        .all()
    )

    return [
        admin_category_response(category)
        for category in categories
    ]


# update category settings and responsible group
@router.patch(
    "/admin/categories/{category_id}",
    response_model=AdminCategoryResponse
)
def update_category(
    category_id: int,
    category_data: CategoryUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):
    # retrieve selected category
    category = db.get(Category, category_id)

    if category is None:
        raise HTTPException(
            status_code=404,
            detail="Category not found"
        )

    # determine responsible specialist group
    group = category.group

    if category_data.default_group_id is not None:
        group = db.get(
            SpecialistGroup,
            category_data.default_group_id
        )

        if group is None:
            raise HTTPException(
                status_code=404,
                detail="Specialist group not found"
            )

        # prevent mapping categories to inactive groups
        if not group.is_active:
            raise HTTPException(
                status_code=409,
                detail="Specialist group is inactive"
            )

    # determine updated category activity
    new_is_active = category.is_active

    if category_data.is_active is not None:
        new_is_active = category_data.is_active

    # active categories must have an active responsible group
    if new_is_active and not group.is_active:
        raise HTTPException(
            status_code=409,
            detail="Active category requires an active specialist group"
        )

    # update category description
    if "description" in category_data.model_fields_set:
        category.description = category_data.description
        
    # update responsible specialist group
    category.group = group

    # update category activity
    category.is_active = new_is_active

    # save category changes
    db.commit()
    db.refresh(category)

    return admin_category_response(category)
