from typing import Literal
from pydantic import BaseModel, Field, ConfigDict
from datetime import datetime

class TicketCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    title: str = Field(min_length=3, max_length=255)
    description: str = Field(min_length=10, max_lenght=5000)
    location: str = Field(min_length=1, max_length=255)

    affected_scope: Literal[
        "individual", "multiple", "department", "organization"
    ]

    work_continuity: Literal[
        "full", "partial", "none"
    ]

    alternative_available: Literal[
        "yes", "no", "not_applicable"
    ]

    safety_risk: bool = Field(strict=True)

class TicketClassificationUpdate(BaseModel):
    category_id: int = Field(gt=0)

class TicketResponse(BaseModel):
    id: int
    title: str
    description: str
    location: str
    affected_scope: str
    work_continuity: str
    alternative_available: str
    safety_risk: bool
    status: str
    classification_status: str
    category_id: int | None
    assigned_group_id: int | None
    assigned_specialist_id: int | None
    assigned_specialist_name: str | None
    priority: str | None
    impact: str | None
    urgency: str | None
    category_name: str | None = None
    assigned_group_name: str | None = None
    # ticket information
    created_at: datetime
    updated_at: datetime
    created_by: int
    requester_name: str
    status_id: int
    priority_id: int | None
    classification_method: str | None

    # original automatic processing results
    predicted_category_id: int | None = None
    predicted_category_name: str | None = None
    classification_score: float | None = None
    initial_priority_id: int | None = None
    initial_priority_name: str | None = None

    model_config = {"from_attributes": True}

class LoginRequest(BaseModel):
    email: str
    password: str

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"

class UserResponse(BaseModel):
    user_id: int
    email: str
    full_name: str
    role: str

class CategoryResponse(BaseModel):
    category_id: int
    category_name: str
    description: str | None
    default_group_id: int
    default_group_name: str

class TicketPriorityUpdate(BaseModel):
    priority_id: int = Field(gt=0)

class PriorityResponse(BaseModel):
    priority_id: int
    priority_name: str
    level: int

class TicketAssignmentUpdate(BaseModel):
    specialist_id: int = Field(gt=0)

class SpecialistResponse(BaseModel):
    user_id: int
    full_name: str

class TicketStatusUpdate(BaseModel):
    status: Literal[
        "in_progress",
        "solved",
        "closed"
    ]

class TicketHistoryResponse(BaseModel):
    history_id: int
    change_type: str
    change_source: str
    changed_by: int | None
    changed_by_name: str | None
    old_value: str | None
    new_value: str | None
    changed_at: datetime

class MessageCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    message_text: str = Field(min_length=1, max_length=5000)

class MessageResponse(BaseModel):
    message_id: int
    ticket_id: int
    sender_id: int
    sender_name: str
    message_text: str
    created_at: datetime

class UserCreate(BaseModel):
    email: str = Field(
        min_length=3,
        max_length=255,
        pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
    )
    full_name: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    role_id: int = Field(gt=0)


class UserUpdate(BaseModel):
    full_name: str | None = Field(
        default=None,
        min_length=1,
        max_length=255
    )
    role_id: int | None = Field(default=None, gt=0)
    is_active: bool | None = Field(default=None, strict=True)


class AdminUserResponse(UserResponse):
    role_id: int
    is_active: bool
    created_at: datetime


class RoleResponse(BaseModel):
    role_id: int
    role_name: str

class GroupCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    group_name: str = Field(min_length=1, max_length=255)
    description: str | None = None


class GroupUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    group_name: str | None = Field(
        default=None,
        min_length=1,
        max_length=255
    )
    description: str | None = None
    is_active: bool | None = Field(default=None, strict=True)


class GroupResponse(BaseModel):
    group_id: int
    group_name: str
    description: str | None
    is_active: bool

    model_config = ConfigDict(from_attributes=True)

class GroupMemberCreate(BaseModel):
    user_id: int = Field(gt=0)

class GroupMemberResponse(BaseModel):
    user_id: int
    full_name: str
    email: str
    is_active: bool

    model_config = ConfigDict(from_attributes=True)

class CategoryUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    description: str | None = None
    default_group_id: int | None = Field(default=None, gt=0)
    is_active: bool | None = Field(default=None, strict=True)


class AdminCategoryResponse(CategoryResponse):
    is_active: bool
    default_group_is_active: bool

class TicketGroupUpdate(BaseModel):
    group_id: int = Field(gt=0)

class StatusResponse(BaseModel):
    status_id: int
    status_name: str

    model_config = ConfigDict(from_attributes=True)
