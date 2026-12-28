from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

Identifier = Annotated[int, Field(ge=1, le=2**63 - 1)]
BookingStatus = Literal["pending", "confirmed", "cancelled"]


class TokenRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"


class CreateResourceRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    capacity: int = Field(ge=1, le=500, strict=True)
    is_active: bool = True


class ResourceResponse(CreateResourceRequest):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime


class Slot(BaseModel):
    starts_at: AwareDatetime
    ends_at: AwareDatetime


class AvailabilityResponse(BaseModel):
    resource_id: int
    date: date
    slots: list[Slot]


class CreateBookingRequest(Slot):
    resource_id: Identifier
    comment: str | None = Field(default=None, max_length=500)


class BookingResponse(CreateBookingRequest):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: int
    status: BookingStatus
    created_at: datetime
    calendar_data_stale: bool


class CreateReportRequest(BaseModel):
    period_start: AwareDatetime
    period_end: AwareDatetime


class ReportSummary(CreateReportRequest):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime


class UsageItem(BaseModel):
    resource_id: int
    resource_name: str
    occupied_hours: float


class ReportResponse(ReportSummary):
    items: list[UsageItem]


class Pagination(BaseModel):
    total: int
    limit: int
    offset: int
    has_more: bool


class Page[T](BaseModel):
    data: list[T]
    pagination: Pagination
