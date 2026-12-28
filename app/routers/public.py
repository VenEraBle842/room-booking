from fastapi import APIRouter

from app.dependencies import DB, Key
from app.schemas import TokenRequest, TokenResponse
from app.services.auth import issue_token

router = APIRouter()


@router.get("/health", operation_id="healthCheck")
async def health():
    return {"status": "ok"}


@router.post("/auth/token", operation_id="issueToken", response_model=TokenResponse)
async def token(data: TokenRequest, db: DB, key: Key):
    return await issue_token(db, data, key)
