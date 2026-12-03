from datetime import datetime, timezone

from sqlalchemy import (
    Column, Integer, String, Text, DateTime, Float,
    ForeignKey, Boolean, UniqueConstraint, CheckConstraint
)
from sqlalchemy.orm import relationship

from database import Base


class Role(Base):
    __tablename__ = "roles"

    role_id = Column(Integer, primary_key=True)
    role_name = Column(String(30), unique=True, nullable=False)

    users = relationship("User", back_populates="role")


class User(Base):
    __tablename__ = "users"

    user_id = Column(Integer, primary_key=True)
    role_id = Column(
        Integer, ForeignKey("roles.role_id"), nullable=False
    )
    email = Column(String(255), unique=True, nullable=False)
    full_name = Column(String(255), nullable=False)
    password_hash = Column(String(255), nullable=False)
    is_active = Column(Boolean, nullable=False, default=True) # is account active?

    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    role = relationship("Role", back_populates="users")
    memberships = relationship("GroupMembership", back_populates="user")


class SpecialistGroup(Base):
    __tablename__ = "specialist_groups"

    group_id = Column(Integer, primary_key=True)
    group_name = Column(String(255), unique=True, nullable=False)
    description = Column(Text, nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)

    memberships = relationship("GroupMembership", back_populates="group")
    categories = relationship("Category", back_populates="group")


class GroupMembership(Base):
    __tablename__ = "user_specialist_groups"

    user_id = Column(
        Integer, ForeignKey("users.user_id"), primary_key=True
    )
    group_id = Column(
        Integer, ForeignKey("specialist_groups.group_id"), primary_key=True
    )

    user = relationship("User", back_populates="memberships")
    group = relationship("SpecialistGroup", back_populates="memberships")


class Category(Base):
    __tablename__ = "categories"

    category_id = Column(Integer, primary_key=True)
    category_name = Column(String(255), unique=True, nullable=False)
    description = Column(Text, nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)

    default_group_id = Column(
        Integer, ForeignKey("specialist_groups.group_id"), nullable=False
    )

    group = relationship("SpecialistGroup", back_populates="categories")


class Priority(Base):
    __tablename__ = "priorities"

    priority_id = Column(Integer, primary_key=True)
    priority_name = Column(String(30), unique=True, nullable=False)
    level = Column(Integer, unique=True, nullable=False)
    is_active = Column(Boolean, nullable=False, default=True)


class Status(Base):
    __tablename__ = "statuses"

    status_id = Column(Integer, primary_key=True)
    status_name = Column(String(30), unique=True, nullable=False)


class Ticket(Base):
    __tablename__ = "tickets"

    # allowed field values
    __table_args__ = (
        CheckConstraint(
            "affected_scope IN ('individual', 'multiple', 'department', 'organization')",
            name="check_affected_scope"
        ),
        CheckConstraint(
            "work_continuity IN ('full', 'partial', 'none')",
            name="check_work_continuity"
        ),
        CheckConstraint(
            "alternative_available IN ('yes', 'no', 'not_applicable')",
            name="check_alternative_available"
        ),
        CheckConstraint(
            "impact IN ('low', 'medium', 'high')",
            name="check_impact"
        ),
        CheckConstraint(
            "urgency IN ('low', 'medium', 'high')",
            name="check_urgency"
        ),
        CheckConstraint(
            "classification_status IN ('pending', 'completed', 'manual_review')",
            name="check_classification_status"
        ),
        CheckConstraint(
            "classification_method IN ('ml', 'manual')",
            name="check_classification_method"
        ),
    )

    ticket_id = Column(Integer, primary_key=True)

    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=False)

    # additional info
    location = Column(String(255), nullable=False)
    affected_scope = Column(String(20), nullable=False)
    work_continuity = Column(String(20), nullable=False)
    alternative_available = Column(String(20), nullable=False)
    safety_risk = Column(Boolean, nullable=False)

    created_by = Column(
        Integer, ForeignKey("users.user_id"), nullable=False
    )

    # current category and priority
    category_id = Column(
        Integer, ForeignKey("categories.category_id"), nullable=True
    )
    priority_id = Column(
        Integer, ForeignKey("priorities.priority_id"), nullable=True
    )

    # initial automatic processing results
    predicted_category_id = Column(
        Integer, ForeignKey("categories.category_id"), nullable=True
    )
    initial_priority_id = Column(
        Integer, ForeignKey("priorities.priority_id"), nullable=True
    )
    classification_score = Column(Float, nullable=True)

    # assigned group and specialist
    group_id = Column(
        Integer, ForeignKey("specialist_groups.group_id"), nullable=True
    )
    assigned_specialist_id = Column(
        Integer, ForeignKey("users.user_id"), nullable=True
    )

    impact = Column(String(20), nullable=True)
    urgency = Column(String(20), nullable=True)

    status_id = Column(
        Integer, ForeignKey("statuses.status_id"), nullable=False
    )

    classification_status = Column(
        String(30), nullable=False, default="pending"
    )
    classification_method = Column(String(30), nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    requester = relationship("User", foreign_keys=[created_by])

    assigned_specialist = relationship(
        "User", foreign_keys=[assigned_specialist_id]
    )

    category = relationship(
        "Category", foreign_keys=[category_id]
    )

    predicted_category = relationship(
        "Category", foreign_keys=[predicted_category_id]
    )

    priority = relationship(
        "Priority", foreign_keys=[priority_id]
    )

    initial_priority = relationship(
        "Priority", foreign_keys=[initial_priority_id]
    )

    assigned_group = relationship("SpecialistGroup")
    status = relationship("Status")

    messages = relationship("Message", back_populates="ticket")
    history = relationship("TicketHistory", back_populates="ticket")


class Message(Base):
    __tablename__ = "messages"

    message_id = Column(Integer, primary_key=True)

    ticket_id = Column(
        Integer, ForeignKey("tickets.ticket_id"), nullable=False
    )
    sender_id = Column(
        Integer, ForeignKey("users.user_id"), nullable=False
    )

    message_text = Column(Text, nullable=False)

    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    ticket = relationship("Ticket", back_populates="messages")
    sender = relationship("User")


class TicketHistory(Base):
    __tablename__ = "ticket_history"

    __table_args__ = (
        CheckConstraint(
            "change_source IN ('system', 'user')",
            name="check_change_source"
        ),
    )

    history_id = Column(Integer, primary_key=True)

    ticket_id = Column(
        Integer, ForeignKey("tickets.ticket_id"), nullable=False
    )
    changed_by = Column(
        Integer, ForeignKey("users.user_id"), nullable=True
    )

    change_source = Column(String(30), nullable=False)
    change_type = Column(String(50), nullable=False)

    old_value = Column(Text, nullable=True)
    new_value = Column(Text, nullable=True)

    changed_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    ticket = relationship("Ticket", back_populates="history")
    changed_by_user = relationship("User")