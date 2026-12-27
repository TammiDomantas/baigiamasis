from fastapi import HTTPException
from sqlalchemy.orm import Session

from models import (
    Ticket, User, Status, SpecialistGroup, GroupMembership,
    TicketHistory, Message
)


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
