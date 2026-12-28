from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Header, Query, Response
from pydantic import AwareDatetime

from app.dependencies import DB, CalendarClient, Limit, Offset, UserId
from app.schemas import BookingResponse, BookingStatus, CreateBookingRequest, Identifier, Page
from app.services import bookings

router = APIRouter(prefix="/bookings")


@router.get("", operation_id="listBookings", response_model=Page[BookingResponse])
async def listing(
    db: DB,
    user: UserId,
    limit: Limit,
    offset: Offset = 0,
    resource_id: Identifier | None = None,
    status: BookingStatus | None = None,
    lower: Annotated[AwareDatetime | None, Query(alias="from")] = None,
    to: AwareDatetime | None = None,
    sort: str = "starts_at",
):
    return await bookings.listing(db, user, resource_id, status, lower, to, sort, limit, offset)


@router.post("", operation_id="createBooking", status_code=201, response_model=BookingResponse)
async def create(
    data: CreateBookingRequest,
    user: UserId,
    db: DB,
    calendar: CalendarClient,
    response: Response,
    key: Annotated[UUID, Header(alias="Idempotency-Key")],
):
    booking = await bookings.create(db, calendar, user, key, data)
    response.headers["Location"] = f"/api/v1/bookings/{booking.id}"
    return booking


@router.get("/{booking_id}", operation_id="getBooking", response_model=BookingResponse)
async def get(booking_id: Identifier, db: DB, user: UserId):
    return await bookings.get(db, user, booking_id)


@router.post("/{booking_id}/confirm", operation_id="confirmBooking", response_model=BookingResponse)
async def confirm(booking_id: Identifier, db: DB, user: UserId):
    return await bookings.change(db, user, booking_id, "confirmed")


@router.post("/{booking_id}/cancel", operation_id="cancelBooking", response_model=BookingResponse)
async def cancel(booking_id: Identifier, db: DB, user: UserId):
    return await bookings.change(db, user, booking_id, "cancelled")
