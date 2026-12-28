from datetime import date as Date

from fastapi import APIRouter, Response

from app.dependencies import DB, AdminId, Limit, Offset, UserId
from app.schemas import (
    AvailabilityResponse,
    CreateResourceRequest,
    Identifier,
    Page,
    ResourceResponse,
)
from app.services import resources

router = APIRouter(prefix="/resources")


@router.get("", operation_id="listResources", response_model=Page[ResourceResponse])
async def listing(
    db: DB, user: UserId, limit: Limit, offset: Offset = 0, is_active: bool | None = None
):
    return await resources.listing(db, is_active, limit, offset)


@router.post("", operation_id="createResource", status_code=201, response_model=ResourceResponse)
async def create(data: CreateResourceRequest, admin: AdminId, db: DB, response: Response):
    room = await resources.create(db, data)
    response.headers["Location"] = f"/api/v1/resources/{room.id}"
    return room


@router.get("/{resource_id}", operation_id="getResource", response_model=ResourceResponse)
async def get(resource_id: Identifier, db: DB, user: UserId):
    return await resources.get(db, resource_id)


@router.get(
    "/{resource_id}/availability",
    operation_id="getResourceAvailability",
    response_model=AvailabilityResponse,
)
async def availability(resource_id: Identifier, date: Date, db: DB, user: UserId):
    return await resources.availability(db, resource_id, date)
