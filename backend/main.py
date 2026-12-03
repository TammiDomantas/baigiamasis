from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session
from database import SessionLocal
from models import Ticket, User, Category
from schemas import TicketCreate, TicketResponse
from classifier import classify_ticket
from priority import calculate_priority
from fastapi.responses import FileResponse
from pathlib import Path
import logging

app = FastAPI(title="Helpdesk API")

logger = logging.getLogger(__name__)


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


@app.get("/")
def home():
    return {"message": "Helpdesk API is running"}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post(
    "/tickets",
    response_model=TicketResponse,
    status_code=201
)
def create_ticket(
    ticket_data: TicketCreate,
    db: Session = Depends(get_db)
):
    requester = db.query(User).filter_by(
        email="test@example.com",
        is_active=True
    ).first()

    if requester is None:
        raise HTTPException(
            status_code=500,
            detail="Development test user is missing or inactive"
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
        requester_id=requester.id,
        status="new",
        classification_status="pending"
    )

    db.add(ticket)
    db.commit()
    db.refresh(ticket)

    ticket_id = ticket.id

    # automatically process ticket
    try:
        # calculate impact, urgency and priority
        impact, urgency, priority = calculate_priority(
            ticket.affected_scope,
            ticket.work_continuity,
            ticket.alternative_available,
            ticket.safety_risk
        )

        ticket.impact = impact
        ticket.urgency = urgency
        ticket.priority = priority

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

        # check classification reliability
        if reliable:
            category = db.query(Category).filter_by(
                name=predicted_category
            ).first()
            
            if category is None:
                raise ValueError("Predicted category not found")
            # assign category and specialist group
            ticket.category_id = category.id
            ticket.assigned_group_id = category.group_id
            ticket.classification_status = "completed"
            ticket.classification_method = "ml"

        else:
            # leave unreliable classifications for manual review
            ticket.category_id = None
            ticket.assigned_group_id = None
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
        "id": ticket.id,
        "title": ticket.title,
        "description": ticket.description,
        "location": ticket.location,
        "affected_scope": ticket.affected_scope,
        "work_continuity": ticket.work_continuity,
        "alternative_available": ticket.alternative_available,
        "safety_risk": ticket.safety_risk,
        "status": ticket.status,
        "classification_status": ticket.classification_status,
        "category_id": ticket.category_id,
        "assigned_group_id": ticket.assigned_group_id,
        "category_name": ticket.category.name if ticket.category else None,
        "assigned_group_name": (
            ticket.assigned_group.name if ticket.assigned_group else None
        ),
        "impact": ticket.impact,
        "urgency": ticket.urgency,
        "priority": ticket.priority
    }


@app.get("/tickets", response_model=list[TicketResponse])
def list_tickets(db: Session = Depends(get_db)):
    tickets = db.query(Ticket).order_by(Ticket.id.desc()).all()
    return [ticket_response(ticket) for ticket in tickets]