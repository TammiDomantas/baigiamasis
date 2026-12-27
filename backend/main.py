from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session
from database import SessionLocal
from classifier import classify_ticket
from priority import calculate_priority
from fastapi.responses import FileResponse
from pathlib import Path
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from auth import (
    verify_password,
    hash_password,
    create_access_token,
    decode_access_token
)
import logging
from schemas import (
    TicketCreate,
    TicketResponse,
    LoginRequest,
    TokenResponse,
    UserResponse,
    TicketClassificationUpdate,
    CategoryResponse,
    TicketPriorityUpdate,
    PriorityResponse,
    TicketAssignmentUpdate,
    SpecialistResponse,
    TicketStatusUpdate,
    TicketHistoryResponse,
    MessageCreate,
    MessageResponse,
    UserCreate,
    UserUpdate,
    AdminUserResponse,
    RoleResponse,
    GroupCreate,
    GroupUpdate,
    GroupResponse,
    GroupMemberCreate,
    GroupMemberResponse,
    CategoryUpdate,
    AdminCategoryResponse,
    TicketGroupUpdate,
    StatusResponse
)
from models import (
    Ticket, User, Category, Priority, Status,
    SpecialistGroup, GroupMembership, TicketHistory, Message, Role
)
from sqlalchemy.exc import IntegrityError
from sqlalchemy import func

app = FastAPI(title="Helpdesk API")

logger = logging.getLogger(__name__)
security = HTTPBearer(auto_error=False)

@app.get("/app")
def frontend():
    html_path = Path(__file__).resolve().parent / "static" / "index.html"
    return FileResponse(html_path)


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

# filter tickets based on user role and permissions
def build_tickets_query(db: Session, user: User):
    role = user.role.role_name
    query = db.query(Ticket)

    # employees can only access their own tickets
    if role == "user":
        query = query.filter(
            Ticket.created_by == user.user_id
        )

    # specialists can only access tickets from their active groups
    elif role == "specialist":
        group_ids = (
            db.query(GroupMembership.group_id)
            .join(SpecialistGroup)
            .filter(
                GroupMembership.user_id == user.user_id,
                SpecialistGroup.is_active == True
            )
        )

        query = query.filter(
            Ticket.group_id.in_(group_ids)
        )

    # administrators can access all tickets
    elif role == "admin":
        pass

    else:
        raise HTTPException(
            status_code=403,
            detail="Access denied"
        )

    return query

# retrieve a specific ticket and verify access
def get_specific_ticket(
    ticket_id: int,
    db: Session,
    user: User
):
    ticket = build_tickets_query(db, user).filter(
        Ticket.ticket_id == ticket_id
    ).first()

    if ticket is None:
        raise HTTPException(
            status_code=404,
            detail="Ticket not found"
        )

    return ticket

# retrieve eligible specialists from a specific group
def get_group_specialists(db: Session, group_id: int):
    return (
        db.query(User)
        .join(GroupMembership, GroupMembership.user_id == User.user_id)
        .join(
            SpecialistGroup,
            SpecialistGroup.group_id == GroupMembership.group_id
        )
        .filter(
            GroupMembership.group_id == group_id,
            SpecialistGroup.is_active == True,
            User.is_active == True,
            User.role.has(role_name="specialist")
        )
    )

# record ticket changes
def record_ticket_history(
    db: Session,
    ticket_id: int,
    change_type: str,
    old_value: str | None,
    new_value: str | None,
    changed_by: int | None = None,
    change_source: str = "system"
):
    # avoid recording unchanged values
    if old_value == new_value:
        return

    history = TicketHistory(
        ticket_id=ticket_id,
        changed_by=changed_by,
        change_source=change_source,
        change_type=change_type,
        old_value=old_value,
        new_value=new_value
    )

    db.add(history)

# change ticket status
def change_ticket_status(
    db: Session,
    ticket: Ticket,
    new_status: str,
    changed_by: int | None = None,
    change_source: str = "system"
):
    # retrieve current status
    old_status = ticket.status.status_name

    # avoid unnecessary status changes
    if old_status == new_status:
        return

    # retrieve new status from database
    status = db.query(Status).filter_by(
        status_name=new_status
    ).first()

    if status is None:
        raise HTTPException(
            status_code=500,
            detail="Ticket status not found"
        )

    # update ticket status
    ticket.status = status

    # record status change
    record_ticket_history(
        db, ticket.ticket_id,
        "status",
        old_status,
        new_status,
        changed_by,
        change_source
    )


@app.get("/")
def home():
    return {"message": "Helpdesk API is running"}


@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/login", response_model=TokenResponse)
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
@app.get("/me", response_model=UserResponse)
def get_me(
    user: User = Depends(get_current_user)
):
    return {
        "user_id": user.user_id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role.role_name
    }

@app.post(
    "/tickets",
    response_model=TicketResponse,
    status_code=201
)

def create_ticket(
    ticket_data: TicketCreate,
    db: Session = Depends(get_db),
    requester: User = Depends(require_employee)
):
    # find initial ticket status
    status = db.query(Status).filter_by(
        status_name="new"
    ).first()

    if status is None:
        raise HTTPException(
            status_code=500,
            detail="Initial ticket status not found"
        )

    # save ticket before classification
    ticket = Ticket(
        title=ticket_data.title,
        description=ticket_data.description,
        location=ticket_data.location,
        affected_scope=ticket_data.affected_scope,
        work_continuity=ticket_data.work_continuity,
        alternative_available=ticket_data.alternative_available,
        safety_risk=ticket_data.safety_risk,
        created_by=requester.user_id,
        status_id=status.status_id,
        classification_status="pending"
    )

    db.add(ticket)
    db.flush()
    # record ticket creation
    record_ticket_history(
        db, ticket.ticket_id,
        "status",
        None,
        status.status_name,
        requester.user_id,
        "user"
    )

    db.commit()
    db.refresh(ticket)

    ticket_id = ticket.ticket_id

    # automatically process ticket
    try:
        # calculate impact, urgency and priority
        impact, urgency, priority = calculate_priority(
            ticket.affected_scope,
            ticket.work_continuity,
            ticket.alternative_available,
            ticket.safety_risk
        )

        # find calculated priority in database
        priority_record = db.query(Priority).filter_by(
            priority_name=priority,
            is_active=True
        ).first()

        if priority_record is None:
            raise ValueError("Calculated priority not found or inactive")

        ticket.impact = impact
        ticket.urgency = urgency
        ticket.priority_id = priority_record.priority_id
        ticket.initial_priority_id = priority_record.priority_id

        # record calculated impact
        record_ticket_history(
            db, ticket_id,
            "impact",
            None,
            impact
        )

        # record calculated urgency
        record_ticket_history(
            db, ticket_id,
            "urgency",
            None,
            urgency
        )

        # record calculated priority
        record_ticket_history(
            db, ticket_id,
            "priority",
            None,
            priority_record.priority_name
        )

        # save priority results
        db.commit()

        # determine category and classification reliability
        predicted_category, score, reliable = classify_ticket(
            ticket.title,
            ticket.description
        )

        # log classification results
        logger.info(
            "Ticket %s: predicted category=%s, score=%.4f, reliable=%s",
            ticket_id,
            predicted_category,
            score,
            reliable
        )

        # find predicted category in database
        category = db.query(Category).filter_by(
            category_name=predicted_category
        ).first()

        # save original classification results
        ticket.classification_score = score
        ticket.predicted_category_id = (
            category.category_id if category else None
        )

        # check if classification reliable and available
        if (
            reliable
            and category is not None
            and category.is_active
            and category.group is not None
            and category.group.is_active
        ):
            # assign category and specialist group
            ticket.category_id = category.category_id
            ticket.group_id = category.default_group_id
            ticket.classification_status = "completed"
            ticket.classification_method = "ml"
            # record automatic category assignment
            record_ticket_history(
                db, ticket_id,
                "category",
                None,
                category.category_name
            )
            # record automatic specialist group assignment
            record_ticket_history(
                db, ticket_id,
                "group",
                None,
                category.group.group_name
            )
            # record classification method
            record_ticket_history(
                db, ticket_id,
                "classification_method",
                None,
                "ml"
            )

        else:
            # if unreliable or unavailable, leave for manual review
            ticket.category_id = None
            ticket.group_id = None
            ticket.classification_status = "manual_review"
            ticket.classification_method = None


        # record classification status
        record_ticket_history(
            db, ticket_id,
            "classification_status",
            "pending",
            ticket.classification_status
        )
        # save results
        db.commit()
        db.refresh(ticket)

    except Exception:
        logger.exception("Automatic processing failed for ticket %s", ticket_id)

        db.rollback()

        # keep the saved ticket for manual review
        ticket = db.get(Ticket, ticket_id)
        old_classification_status = ticket.classification_status
        ticket.classification_status = "manual_review"

        # record classification status change
        record_ticket_history(
            db, ticket_id,
            "classification_status",
            old_classification_status,
            ticket.classification_status
        )
        db.commit()
        db.refresh(ticket)

    return ticket_response(ticket, requester)


# prepare ticket response
def ticket_response(ticket: Ticket, user: User):

    response = {
        "id": ticket.ticket_id,
        "title": ticket.title,
        "description": ticket.description,
        "location": ticket.location,
        "affected_scope": ticket.affected_scope,
        "work_continuity": ticket.work_continuity,
        "alternative_available": ticket.alternative_available,
        "safety_risk": ticket.safety_risk,
        "status": ticket.status.status_name,
        "status_id": ticket.status_id,
        "classification_status": ticket.classification_status,
        "classification_method": ticket.classification_method,
        "category_id": ticket.category_id,
        "assigned_group_id": ticket.group_id,
        "assigned_specialist_id": ticket.assigned_specialist_id,
        "assigned_specialist_name": (
            ticket.assigned_specialist.full_name
            if ticket.assigned_specialist else None
        ),
        "category_name": (
            ticket.category.category_name
            if ticket.category else None
        ),
        "assigned_group_name": (
            ticket.assigned_group.group_name
            if ticket.assigned_group else None
        ),
        "impact": ticket.impact,
        "urgency": ticket.urgency,
        "priority_id": ticket.priority_id,
        "priority": (
            ticket.priority.priority_name
            if ticket.priority else None
        ),
        "created_at": ticket.created_at,
        "updated_at": ticket.updated_at,
        "created_by": ticket.created_by,
        "requester_name": ticket.requester.full_name
    }

    # provide original automatic results to specialists and administrators
    if user.role.role_name in ("specialist", "admin"):
        response.update({
            "predicted_category_id": ticket.predicted_category_id,
            "predicted_category_name": (
                ticket.predicted_category.category_name
                if ticket.predicted_category else None
            ),
            "classification_score": ticket.classification_score,
            "initial_priority_id": ticket.initial_priority_id,
            "initial_priority_name": (
                ticket.initial_priority.priority_name
                if ticket.initial_priority else None
            )
        })

    return response

# prepare message response
def message_response(message: Message, sender: User):
    return {
        "message_id": message.message_id,
        "ticket_id": message.ticket_id,
        "sender_id": message.sender_id,
        "sender_name": sender.full_name,
        "message_text": message.message_text,
        "created_at": message.created_at
    }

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

@app.get("/tickets", response_model=list[TicketResponse])
def list_tickets(
    category_id: int | None = None,
    priority_id: int | None = None,
    status_id: int | None = None,
    group_id: int | None = None,
    specialist_id: int | None = None,
    classification_status: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    # retrieve tickets accessible to authenticated user
    query = build_tickets_query(db, user)

    # filter by category
    if category_id is not None:
        query = query.filter(Ticket.category_id == category_id)
    # filter by priority
    if priority_id is not None:
        query = query.filter(Ticket.priority_id == priority_id)
    # filter by status
    if status_id is not None:
        query = query.filter(Ticket.status_id == status_id)
    # filter by responsible specialist group
    if group_id is not None:
        query = query.filter(Ticket.group_id == group_id)
    # filter by assigned specialist
    if specialist_id is not None:
        query = query.filter(
            Ticket.assigned_specialist_id == specialist_id
        )
    # filter by classification status
    if classification_status is not None:
        query = query.filter(
            Ticket.classification_status == classification_status
        )

    # retrieve filtered tickets, newest first
    tickets = query.order_by(Ticket.ticket_id.desc()).all()
    
    return [ticket_response(ticket, user) for ticket in tickets]

# retrieve individual ticket
@app.get("/tickets/{ticket_id}", response_model=TicketResponse)
def get_ticket(
    ticket_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    ticket = get_specific_ticket(
        ticket_id, db, user
    )

    return ticket_response(ticket, user)

# manually classify ticket
@app.patch(
    "/tickets/{ticket_id}/classification",
    response_model=TicketResponse
)
def update_ticket_classification(
    ticket_id: int,
    classification_data: TicketClassificationUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_specialist_or_admin)
):
    # retrieve ticket
    ticket = get_specific_ticket(ticket_id, db, user)

    # prevent classification changes to finished tickets
    if ticket.status.status_name in ("solved", "closed"):
        raise HTTPException(
            status_code=409,
            detail="Finished tickets cannot be reclassified"
        )

    # only administrators can manually classify unclassified tickets
    if (
        ticket.classification_status == "manual_review"
        and user.role.role_name != "admin"
    ):
        raise HTTPException(
            status_code=403,
            detail="Manual classification requires administrator access"
        )

    # check if ticket requires manual classification
    if ticket.classification_status not in ("manual_review", "completed"):
        raise HTTPException(
            status_code=409,
            detail="Ticket is not available for manual classification"
        )

    # require priority before completing manual classification
    if ticket.priority_id is None:
        raise HTTPException(
            status_code=409,
            detail="Ticket priority must be assigned first"
        )

    # find selected active category
    category = db.query(Category).filter_by(
        category_id=classification_data.category_id,
        is_active=True
    ).first()

    if category is None:
        raise HTTPException(
            status_code=404,
            detail="Category not found or inactive"
        )

    # check if responsible specialist group is available
    if category.group is None or not category.group.is_active:
        raise HTTPException(
            status_code=400,
            detail="Specialist group unavailable"
        )

    # check if selected category is already assigned
    if (
        ticket.classification_status == "completed"
        and ticket.category_id == category.category_id
    ):
        return ticket_response(ticket, user)

    # store previous classification values
    old_category = (
        ticket.category.category_name if ticket.category else None
    )

    old_group = (
        ticket.assigned_group.group_name
        if ticket.assigned_group else None
    )

    old_method = ticket.classification_method
    old_classification_status = ticket.classification_status

    old_specialist = (
        str(ticket.assigned_specialist_id)
        if ticket.assigned_specialist_id is not None else None
    )

    # check specialist eligibility if responsible group changes
    if (
        ticket.group_id != category.default_group_id
        and ticket.assigned_specialist_id is not None
    ):
        specialist = (
            get_group_specialists(db, category.default_group_id)
            .filter(User.user_id == ticket.assigned_specialist_id)
            .first()
        )
        # remove specialist if unavailable in the new group
        if specialist is None:
            ticket.assigned_specialist_id = None
            # reset status of unresolved tickets
            if ticket.status.status_name in ("assigned", "in_progress"):
                change_ticket_status(
                    db,
                    ticket,
                    "new"
                )

    # manually assign category and specialist group
    ticket.category_id = category.category_id
    ticket.group_id = category.default_group_id
    ticket.classification_status = "completed"
    ticket.classification_method = "manual"

    # record category change
    record_ticket_history(
        db, ticket.ticket_id,
        "category",
        old_category,
        category.category_name,
        user.user_id,
        "user"
    )

    # record specialist group change
    record_ticket_history(
        db, ticket.ticket_id,
        "group",
        old_group,
        category.group.group_name,
        user.user_id,
        "user"
    )

    # record classification method change
    record_ticket_history(
        db, ticket.ticket_id,
        "classification_method",
        old_method,
        ticket.classification_method,
        user.user_id,
        "user"
    )

    # record classification status change
    record_ticket_history(
        db, ticket.ticket_id,
        "classification_status",
        old_classification_status,
        ticket.classification_status,
        user.user_id,
        "user"
    )

    # record specialist assignment change
    record_ticket_history(
        db, ticket.ticket_id,
        "assigned_specialist",
        old_specialist,
        str(ticket.assigned_specialist_id)
        if ticket.assigned_specialist_id is not None else None,
        user.user_id,
        "user"
    )

    # save classification results
    db.commit()
    db.refresh(ticket)

    return ticket_response(ticket, user)

# retrieve available categories
@app.get("/categories", response_model=list[CategoryResponse])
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
@app.get("/priorities", response_model=list[PriorityResponse])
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

# manually adjust ticket priority
@app.patch(
    "/tickets/{ticket_id}/priority",
    response_model=TicketResponse
)
def update_ticket_priority(
    ticket_id: int,
    priority_data: TicketPriorityUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_specialist_or_admin)
):
    # retrieve ticket
    ticket = get_specific_ticket(ticket_id, db, user)

    # prevent changes during automatic processing
    if ticket.classification_status == "pending":
        raise HTTPException(
            status_code=409,
            detail="Ticket is still being processed"
        )

    # prevent priority changes to finished tickets
    if ticket.status.status_name in ("solved", "closed"):
        raise HTTPException(
            status_code=409,
            detail="Finished ticket priority cannot be changed"
        )
    
    # find selected active priority
    priority = db.query(Priority).filter_by(
        priority_id=priority_data.priority_id,
        is_active=True
    ).first()
    if priority is None:
        raise HTTPException(
            status_code=404,
            detail="Priority not found or inactive"
        )
    
    # prevent lowering priority of safety-related tickets
    if ticket.safety_risk and priority.priority_name != "critical":
        raise HTTPException(
            status_code=409,
            detail="Safety-related tickets require critical priority"
        )

    # check if selected priority is already assigned
    if ticket.priority_id == priority.priority_id:
        return ticket_response(ticket, user)

    # store previous priority
    old_priority = (
        ticket.priority.priority_name
        if ticket.priority else None
    )

    # update current priority
    ticket.priority_id = priority.priority_id

    # record priority change
    record_ticket_history(
        db, ticket.ticket_id,
        "priority",
        old_priority,
        priority.priority_name,
        user.user_id,
        "user"
    )

    # save changes
    db.commit()
    db.refresh(ticket)

    return ticket_response(ticket, user)

# retrieve specialists available for ticket assignment
@app.get(
    "/tickets/{ticket_id}/specialists",
    response_model=list[SpecialistResponse]
)
def list_ticket_specialists(
    ticket_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_specialist_or_admin)
):
    # retrieve ticket and verify access
    ticket = get_specific_ticket(ticket_id, db, user)

    # check if ticket has an assigned group
    if ticket.group_id is None:
        return []

    # retrieve eligible specialists
    specialists = (
        get_group_specialists(db, ticket.group_id)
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

# manually assign ticket to a specialist group
@app.patch(
    "/tickets/{ticket_id}/group",
    response_model=TicketResponse
)
def update_ticket_group(
    ticket_id: int,
    group_data: TicketGroupUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):
    # retrieve ticket
    ticket = get_specific_ticket(ticket_id, db, admin)

    # prevent group changes to finished tickets
    if ticket.status.status_name in ("solved", "closed"):
        raise HTTPException(
            status_code=409,
            detail="Finished tickets cannot be reassigned"
        )

    # ticket must have a confirmed category
    if (
        ticket.category_id is None
        or ticket.classification_status != "completed"
    ):
        raise HTTPException(
            status_code=409,
            detail="Ticket must be classified before group assignment"
        )

    # retrieve selected active specialist group
    group = db.query(SpecialistGroup).filter_by(
        group_id=group_data.group_id,
        is_active=True
    ).first()

    if group is None:
        raise HTTPException(
            status_code=404,
            detail="Specialist group not found or inactive"
        )

    # avoid unnecessary assignment changes
    if ticket.group_id == group.group_id:
        return ticket_response(ticket, admin)

    # store previous group
    old_group = (
        ticket.assigned_group.group_name
        if ticket.assigned_group else None
    )

    # store previous assigned specialist
    old_specialist = (
        str(ticket.assigned_specialist_id)
        if ticket.assigned_specialist_id is not None else None
    )

    # check specialist eligibility in the new group
    if ticket.assigned_specialist_id is not None:
        specialist = (
            get_group_specialists(db, group.group_id)
            .filter(
                User.user_id == ticket.assigned_specialist_id
            )
            .first()
        )

        # remove specialist if unavailable in the new group
        if specialist is None:
            ticket.assigned_specialist_id = None

            # reset status of unresolved tickets
            if ticket.status.status_name in (
                "assigned", "in_progress"
            ):
                change_ticket_status(
                    db,
                    ticket,
                    "new"
                )

    # assign selected specialist group
    ticket.group_id = group.group_id

    # record specialist group change
    record_ticket_history(
        db, ticket.ticket_id,
        "group",
        old_group,
        group.group_name,
        admin.user_id,
        "user"
    )

    # record specialist assignment change
    record_ticket_history(
        db, ticket.ticket_id,
        "assigned_specialist",
        old_specialist,
        str(ticket.assigned_specialist_id)
        if ticket.assigned_specialist_id is not None else None,
        admin.user_id,
        "user"
    )

    # save assignment changes
    db.commit()
    db.refresh(ticket)

    return ticket_response(ticket, admin)


# manually assign ticket to a specialist
@app.patch(
    "/tickets/{ticket_id}/assignment",
    response_model=TicketResponse
)
def update_ticket_assignment(
    ticket_id: int,
    assignment_data: TicketAssignmentUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_specialist_or_admin)
):
    # retrieve ticket and verify access
    ticket = get_specific_ticket(ticket_id, db, user)

    # check if ticket processing is complete
    if (
        ticket.classification_status != "completed"
        or ticket.category_id is None
        or ticket.priority_id is None
    ):
        raise HTTPException(
            status_code=409,
            detail="Ticket processing must be completed before assignment"
        )

    # check current ticket status
    old_status = ticket.status.status_name

    if old_status not in ("new", "assigned", "in_progress"):
        raise HTTPException(
            status_code=409,
            detail="Ticket is not available for assignment"
        )

    # check if ticket has an active specialist group
    if (
        ticket.assigned_group is None
        or not ticket.assigned_group.is_active
    ):
        raise HTTPException(
            status_code=409,
            detail="Ticket has no active specialist group"
        )

    # find selected specialist in responsible group
    specialist = (
        get_group_specialists(db, ticket.group_id)
        .filter(User.user_id == assignment_data.specialist_id)
        .first()
    )

    if specialist is None:
        raise HTTPException(
            status_code=404,
            detail="Specialist unavailable in responsible group"
        )

    # check if specialist is already assigned
    if ticket.assigned_specialist_id == specialist.user_id:
        return ticket_response(ticket, user)

    # store previous specialist
    old_specialist = (
        str(ticket.assigned_specialist_id)
        if ticket.assigned_specialist_id is not None else None
    )

    # change status when assigning a new ticket
    if old_status == "new":
        change_ticket_status(
            db,
            ticket,
            "assigned",
            user.user_id,
            "user"
        )

    # assign selected specialist
    ticket.assigned_specialist_id = specialist.user_id

    # record specialist assignment
    record_ticket_history(
        db, ticket.ticket_id,
        "assigned_specialist",
        old_specialist,
        str(specialist.user_id),
        user.user_id,
        "user"
    )

    # save assignment and status changes
    db.commit()
    db.refresh(ticket)

    return ticket_response(ticket, user)

# manually change ticket status
@app.patch(
    "/tickets/{ticket_id}/status",
    response_model=TicketResponse
)
def update_ticket_status(
    ticket_id: int,
    status_data: TicketStatusUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    # retrieve ticket and verify access
    ticket = get_specific_ticket(ticket_id, db, user)

    current_status = ticket.status.status_name
    new_status = status_data.status
    role = user.role.role_name

    # prevent changes to closed tickets
    if current_status == "closed":
        raise HTTPException(
            status_code=409,
            detail="Closed tickets cannot be reopened"
        )

    # check if user is the assigned specialist
    is_assigned_specialist = (
        role == "specialist"
        and ticket.assigned_specialist_id == user.user_id
    )

    # check if user is the ticket requester
    is_requester = (
        role == "user"
        and ticket.created_by == user.user_id
    )

    # define allowed manual status transitions
    allowed_transitions = {
        ("assigned", "in_progress"),
        ("in_progress", "solved"),
        ("solved", "closed"),
        ("solved", "in_progress")
    }

    # validate status transition
    if (current_status, new_status) not in allowed_transitions:
        raise HTTPException(
            status_code=409,
            detail="Invalid ticket status transition"
        )

    # only assigned specialist can start or resolve ticket
    if current_status in ("assigned", "in_progress"):
        if not is_assigned_specialist:
            raise HTTPException(
                status_code=403,
                detail="Assigned specialist access required"
            )

    # only requester or administrator can close or reopen
    elif current_status == "solved":
        if not (is_requester or role == "admin"):
            raise HTTPException(
                status_code=403,
                detail="Requester or administrator access required"
            )

    # reopened tickets must have an eligible specialist
    if current_status == "solved" and new_status == "in_progress":
        if (
            ticket.group_id is None
            or ticket.assigned_specialist_id is None
            or get_group_specialists(db, ticket.group_id)
            .filter(User.user_id == ticket.assigned_specialist_id)
            .first() is None
        ):
            raise HTTPException(
                status_code=409,
                detail="Ticket has no eligible assigned specialist"
            )

    # change status and record history
    change_ticket_status(
        db,
        ticket,
        new_status,
        user.user_id,
        "user"
    )

    # save changes
    db.commit()
    db.refresh(ticket)

    return ticket_response(ticket, user)


# retrieve ticket change history
@app.get(
    "/tickets/{ticket_id}/history",
    response_model=list[TicketHistoryResponse]
)
def get_ticket_history(
    ticket_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    # retrieve ticket and verify access
    ticket = get_specific_ticket(ticket_id, db, user)

    # retrieve ticket history in chronological order
    history = (
        db.query(TicketHistory)
        .filter(TicketHistory.ticket_id == ticket.ticket_id)
        .order_by(
            TicketHistory.changed_at.asc(),
            TicketHistory.history_id.asc()
        )
        .all()
    )

    # prepare history response
    return [
        {
            "history_id": entry.history_id,
            "change_type": entry.change_type,
            "change_source": entry.change_source,
            "changed_by": entry.changed_by,
            "changed_by_name": (
                entry.changed_by_user.full_name
                if entry.changed_by_user else None
            ),
            "old_value": entry.old_value,
            "new_value": entry.new_value,
            "changed_at": entry.changed_at
        }
        for entry in history
    ]

# retrieve messages associated with a ticket
@app.get(
    "/tickets/{ticket_id}/messages",
    response_model=list[MessageResponse]
)
def get_ticket_messages(
    ticket_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    # retrieve ticket and verify access
    ticket = get_specific_ticket(ticket_id, db, user)

    # retrieve messages and their senders
    messages = (
        db.query(Message, User)
        .join(User, Message.sender_id == User.user_id)
        .filter(Message.ticket_id == ticket.ticket_id)
        .order_by(
            Message.created_at.asc(),
            Message.message_id.asc()
        )
        .all()
    )

    # prepare message responses
    return [
        message_response(message, sender)
        for message, sender in messages
    ]

# send a message associated with a ticket
@app.post(
    "/tickets/{ticket_id}/messages",
    response_model=MessageResponse,
    status_code=201
)
def create_ticket_message(
    ticket_id: int,
    message_data: MessageCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    # only employees and specialists can send messages
    if user.role.role_name not in ("user", "specialist"):
        raise HTTPException(
            status_code=403,
            detail="Message submission access denied"
        )

    # retrieve ticket and verify access
    ticket = get_specific_ticket(ticket_id, db, user)

    # prevent sending messages to closed tickets
    if ticket.status.status_name == "closed":
        raise HTTPException(
            status_code=409,
            detail="Cannot send messages to closed tickets"
        )

    # create message
    message = Message(
        ticket_id=ticket.ticket_id,
        sender_id=user.user_id,
        message_text=message_data.message_text
    )

    # save message
    db.add(message)
    db.commit()
    db.refresh(message)

    return message_response(message, user)


# retrieve available user roles
@app.get("/admin/roles", response_model=list[RoleResponse])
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
@app.get("/admin/users", response_model=list[AdminUserResponse])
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
@app.post(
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
@app.patch(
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
@app.get(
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
@app.post(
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
@app.patch(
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
@app.get(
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
@app.post(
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
@app.delete("/admin/groups/{group_id}/members/{user_id}")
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
@app.get(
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
@app.patch(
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

# retrieve available ticket statuses
@app.get("/statuses", response_model=list[StatusResponse])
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
@app.get("/specialists", response_model=list[SpecialistResponse])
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

