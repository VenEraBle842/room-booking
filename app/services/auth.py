import asyncio
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from app.errors import Unauthorized
from app.repositories.common import find_user

hasher = PasswordHasher()


async def issue_token(db, data, secret):
    async with db.begin():
        user = await find_user(db, data.username)
    if user is None:
        raise Unauthorized()
    try:
        await asyncio.to_thread(hasher.verify, user.password_hash, data.password)
    except VerifyMismatchError:
        raise Unauthorized() from None
    claims = {"sub": str(user.id), "role": user.role, "exp": datetime.now(UTC) + timedelta(hours=1)}
    return {"access_token": jwt.encode(claims, secret, algorithm="HS256")}


def identity(token, secret):
    try:
        claims = jwt.decode(
            token, secret, algorithms=["HS256"], options={"require": ["sub", "role", "exp"]}
        )
        return int(claims["sub"]), claims["role"]
    except (jwt.InvalidTokenError, ValueError, TypeError):
        raise Unauthorized() from None
