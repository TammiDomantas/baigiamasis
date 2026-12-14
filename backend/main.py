from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session
from database import SessionLocal
from classifier import classify_ticket
from priority import calculate_priority
from fastapi.responses import FileResponse
from pathlib import Path
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from auth import verify_password, create_access_token, decode_access_token
import logging
from schemas import (
    TicketCreate,
    TicketResponse,
    LoginRequest,
    TokenResponse,
    UserResponse
)
from models import (
    Ticket, User, Category, Priority, Status,
    SpecialistGroup, GroupMembership
)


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

        else:
            # if unreliable or unavailable, leave for manual review
            ticket.category_id = None
            ticket.group_id = None
            ticket.classification_status = "manual_review"
            ticket.classification_method = None


        # save results
        db.commit()
        db.refresh(ticket)

    except Exception:
        logger.exception("Automatic processing failed for ticket %s", ticket_id)

        db.rollback()

        # keep the saved ticket for manual review
        ticket = db.get(Ticket, ticket_id)
        ticket.classification_status = "manual_review"
        db.commit()
        db.refresh(ticket)

    return ticket_response(ticket)


# prepare ticket response
def ticket_response(ticket: Ticket):
    return {
        "id": ticket.ticket_id,
        "title": ticket.title,
        "description": ticket.description,
        "location": ticket.location,
        "affected_scope": ticket.affected_scope,
        "work_continuity": ticket.work_continuity,
        "alternative_available": ticket.alternative_available,
        "safety_risk": ticket.safety_risk,
        "status": ticket.status.status_name,
        "classification_status": ticket.classification_status,
        "category_id": ticket.category_id,
        "assigned_group_id": ticket.group_id,
        "category_name": ticket.category.category_name if ticket.category else None,
        "assigned_group_name": (
            ticket.assigned_group.group_name if ticket.assigned_group else None
        ),
        "impact": ticket.impact,
        "urgency": ticket.urgency,
        "priority": (
            ticket.priority.priority_name if ticket.priority else None
        )
    }


@app.get("/tickets", response_model=list[TicketResponse])
def list_tickets(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    role = user.role.role_name
    query = db.query(Ticket)

    # employees can only view their own tickets
    if role == "user":
        query = query.filter(
            Ticket.created_by == user.user_id
        )

    # specialists can only view tickets from their active groups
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

    # administrators can view all tickets
    elif role == "admin":
        pass
    else:
        raise HTTPException(
            status_code=403,
            detail="Access denied"
        )
    
    tickets = query.order_by(
        Ticket.ticket_id.desc()
    ).all()

    return [ticket_response(ticket) for ticket in tickets]