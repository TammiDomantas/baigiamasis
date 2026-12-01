from datetime import datetime, timezone

from sqlalchemy import (
    Column, Integer, String, Text, DateTime,
    ForeignKey, Boolean, UniqueConstraint, CheckConstraint
)
from sqlalchemy.orm import relationship

from database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    email = Column(String(255), unique=True, nullable=False)
    full_name = Column(String(255), nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(30), nullable=False, default="user")
    is_active = Column(Boolean, nullable=False, default=True) # is account active?

    memberships = relationship("GroupMembership", back_populates="user")


class SpecialistGroup(Base):
    __tablename__ = "specialist_groups"

    id = Column(Integer, primary_key=True)
    name = Column(String(255), unique=True, nullable=False)

    memberships = relationship("GroupMembership", back_populates="group")
    categories = relationship("Category", back_populates="group")


class GroupMembership(Base):
    __tablename__ = "group_memberships"

    __table_args__ = (
        UniqueConstraint("user_id", "group_id"),
    )

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    group_id = Column(
        Integer, ForeignKey("specialist_groups.id"), nullable=False
    )

    user = relationship("User", back_populates="memberships")
    group = relationship("SpecialistGroup", back_populates="memberships")


class Category(Base):
    __tablename__ = "categories"

    id = Column(Integer, primary_key=True)
    name = Column(String(255), unique=True, nullable=False)
    group_id = Column(
        Integer, ForeignKey("specialist_groups.id"), nullable=False
    )

    group = relationship("SpecialistGroup", back_populates="categories")


class Ticket(Base):
    __tablename__ = "tickets"

    # Allowed field values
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
            "priority IN ('low', 'medium', 'high', 'critical')",
            name="check_priority"
        ),
    )

    id = Column(Integer, primary_key=True)

    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=False)

    # additional info
    location = Column(String(255), nullable=False)
    affected_scope = Column(String(20), nullable=False)
    work_continuity = Column(String(20), nullable=False)
    alternative_available = Column(String(20), nullable=False)
    safety_risk = Column(Boolean, nullable=False)

    requester_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    category_id = Column(Integer, ForeignKey("categories.id"), nullable=True)
    assigned_group_id = Column(
        Integer, ForeignKey("specialist_groups.id"), nullable=True
    )

    impact = Column(String(20), nullable=True)
    urgency = Column(String(20), nullable=True)
    priority = Column(String(20), nullable=True)

    status = Column(String(30), nullable=False, default="new")
    classification_status = Column(
        String(30), nullable=False, default="pending"
    )
    classification_method = Column(String(30), nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    requester = relationship("User", foreign_keys=[requester_id])
    category = relationship("Category")
    assigned_group = relationship("SpecialistGroup")